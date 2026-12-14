import errno
import fcntl
import json
from dataclasses import replace
from pathlib import Path

import pytest

from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.locking.path_access import PathAccess
from photo_keeper.locking.run_locks import RunLocks


@pytest.mark.parametrize(
    "first,second,expected",
    [
        (("cloud:/Camera", "read"), ("CLOUD:/camera/raw", "delete"), True),
        (("cloud:/Camera", "read"), ("cloud:/Camera/raw", "read"), False),
        (("cloud:/Camera", "delete"), ("cloud:/Camera2", "read"), False),
        (("/archive/{year}", "publish"), ("/archive/2024/raw", "delete"), True),
        (("/archive", "delete"), ("cloud:/archive", "delete"), False),
    ],
)
def test_conflicts__is_symmetric(first, second, expected):
    left = PathAccess(path=Path(first[0]), mode=first[1])
    right = PathAccess(path=Path(second[0]), mode=second[1])
    assert left.conflicts(right) is expected
    assert right.conflicts(left) is expected


class TestRunLocks:
    def test_for_user(self, monkeypatch, tmp_path):
        home = tmp_path / "user"
        monkeypatch.setenv("HOME", str(home))
        assert RunLocks.for_user().directory == home / ".local/state/photo-keeper/locks"

    def test_destination__exclusive_writer_is_rejected_while_readers_hold_lock(self, tmp_path):
        with RunLocks.destination(root=tmp_path, shared=True):
            with RunLocks.destination(root=tmp_path, shared=True):
                with (
                    pytest.raises(KeeperError, match="Another copy run"),
                    RunLocks.destination(root=tmp_path),
                ):
                    pytest.fail("exclusive lock acquired")
        with RunLocks.destination(root=tmp_path):
            assert (tmp_path / ".photo-keeper.lock").is_file()

    def test_chain__rejects_duplicate_name_and_releases_it(self, tmp_path):
        locks = RunLocks(directory=tmp_path)
        with locks.chain(name="phone", steps=()):
            with (
                pytest.raises(KeeperError, match="already running"),
                locks.chain(name="phone", steps=()),
            ):
                pytest.fail("duplicate chain acquired a lock")
        with locks.chain(name="phone", steps=()):
            assert list(locks._active_runs()) == [("phone", [])]

    def test__accesses__deletion_of_previous_includes_all_its_routes(self, tmp_path, copy_step):
        video = Layout(tmp_path / "video")
        organize = replace(
            copy_step,
            kind="organize",
            source="previous",
            destination=Layout(tmp_path / "album"),
            routes=(("video", video),),
        )
        last = replace(
            copy_step, source="previous", destination=Layout(tmp_path / "out"), delete_source=True
        )
        assert list(RunLocks._accesses((copy_step, organize, last))) == [
            PathAccess(path=copy_step.destination.path, mode="publish"),
            PathAccess(path=Path("cloud:/inbox"), mode="read"),
            PathAccess(path=organize.destination.path, mode="publish"),
            PathAccess(path=video.path, mode="publish"),
            PathAccess(path=copy_step.destination.path, mode="read"),
            PathAccess(path=last.destination.path, mode="publish"),
            PathAccess(path=organize.destination.path, mode="delete"),
            PathAccess(path=video.path, mode="delete"),
        ]

    def test__active_runs__removes_abandoned_records_and_reads_active_legacy_modes(self, tmp_path):
        stale = tmp_path / ".photo-keeper-run-stale"
        stale.write_text("partial record")
        active = tmp_path / ".photo-keeper-run-active"
        with active.open("w") as record:
            fcntl.flock(record, fcntl.LOCK_EX)
            json.dump(["phone", [["/archive", True], ["cloud:/inbox", False]]], record)
            record.flush()
            assert list(RunLocks(directory=tmp_path)._active_runs()) == [
                (
                    "phone",
                    [
                        PathAccess(path=Path("/archive"), mode="delete"),
                        PathAccess(path=Path("cloud:/inbox"), mode="read"),
                    ],
                )
            ]
        assert not stale.exists()

    def test__open_lock__refuses_symlink(self, tmp_path):
        target = tmp_path / "existing"
        target.write_text("keep")
        alias = tmp_path / "alias"
        alias.symlink_to(target)
        with pytest.raises(OSError) as exc:
            with RunLocks._open_lock(path=alias, create=True):
                pytest.fail("opened a symlink")
        assert exc.value.errno == errno.ELOOP
        assert target.read_text() == "keep"
