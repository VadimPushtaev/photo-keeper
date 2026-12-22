import errno
import fcntl
import json
import os
from dataclasses import replace
from io import StringIO
from pathlib import Path

import pytest

from photo_keeper.bindings.library import library
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.locking.run_locks import RunLocks


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        (("cloud:/Camera", "read"), ("CLOUD:/camera/raw", "delete"), True),
        (("cloud:/Camera", "read"), ("cloud:/Camera/raw", "read"), False),
        (("cloud:/Camera", "delete"), ("cloud:/Camera2", "read"), False),
        (("/archive/{year}", "publish"), ("/archive/2024/raw", "delete"), True),
        (("/archive", "delete"), ("cloud:/archive", "delete"), False),
        (("cloud:/{year}", "delete"), ("cloud:/2024", "read"), False),
        (("/µ/{year}", "read"), ("/Μ/2024", "publish"), True),  # noqa: RUF001
        (("//Straße/{year}/{month}", "delete"), ("/STRASSE/0000/12/file", "read"), True),
        (("/in/{year}/{month}", "delete"), ("/in/２０２５/12", "read"), False),  # noqa: RUF001
        (("/in/{year}/{month}", "delete"), ("/in/2_24/12", "read"), False),
        (("/in/{year}/{month}", "delete"), ("/in/{month}/01", "read"), False),
        (("/in/{year}/{month}", "publish"), ("/in/2025/12/descendant", "publish"), False),
    ],
)
def test_first_lock_conflict__is_symmetric(
    *, first: tuple[str, str], second: tuple[str, str], expected: bool
) -> None:
    _, left = RunLocks._read_record(StringIO(json.dumps(["first", [first]])))
    _, right = RunLocks._read_record(StringIO(json.dumps(["second", [second]])))
    assert library.first_lock_conflict(left, right) == (
        list(first[0].encode()) if expected else None
    )
    assert library.first_lock_conflict(right, left) == (
        list(second[0].encode()) if expected else None
    )


class TestRunLocks:
    def test_for_user(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        home = tmp_path / "user"
        monkeypatch.setenv("HOME", str(home))
        assert RunLocks.for_user().directory == home / ".local/state/photo-keeper/locks"

    def test_destination__exclusive_writer_is_rejected_while_readers_hold_lock(
        self, tmp_path: Path
    ) -> None:
        with (
            RunLocks.destination(root=tmp_path, shared=True),
            RunLocks.destination(root=tmp_path, shared=True),
            pytest.raises(KeeperError, match="Another copy run"),
            RunLocks.destination(root=tmp_path),
        ):
            pytest.fail("exclusive lock acquired")
        with RunLocks.destination(root=tmp_path):
            assert (tmp_path / ".photo-keeper.lock").is_file()

    def test_chain__rejects_duplicate_name_and_releases_it(self, tmp_path: Path) -> None:
        locks = RunLocks(directory=tmp_path)
        with (
            locks.chain(name="phone", steps=()),
            pytest.raises(KeeperError, match="already running"),
            locks.chain(name="phone", steps=()),
        ):
            pytest.fail("duplicate chain acquired a lock")
        with locks.chain(name="phone", steps=()):
            ((name, plan),) = locks._active_runs()
            assert (name, library.lock_entries(plan)) == ("phone", [])

    def test_chain__written_record_covers_deletion_of_previous_and_all_its_routes(
        self, tmp_path: Path, copy_step: StepConfig
    ) -> None:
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
        locks = RunLocks(directory=tmp_path)
        with locks.chain(name="chain", steps=(copy_step, organize, last)):
            (record,) = tmp_path.glob(".photo-keeper-run-*")
            assert json.loads(record.read_text()) == [
                "chain",
                [
                    [str(copy_step.destination.path), "publish"],
                    ["cloud:/inbox", "read"],
                    [str(organize.destination.path), "publish"],
                    [str(video.path), "publish"],
                    [str(copy_step.destination.path), "read"],
                    [str(last.destination.path), "publish"],
                    [str(organize.destination.path), "delete"],
                    [str(video.path), "delete"],
                ],
            ]

    def test__active_runs__removes_abandoned_records_and_reads_active_legacy_modes(
        self, tmp_path: Path
    ) -> None:
        stale = tmp_path / ".photo-keeper-run-stale"
        stale.write_text("partial record")
        active = tmp_path / ".photo-keeper-run-active"
        with active.open("w") as record:
            fcntl.flock(record, fcntl.LOCK_EX)
            json.dump(["phone", [["/archive", True], ["cloud:/inbox", False]]], record)
            record.flush()
            ((name, plan),) = RunLocks(directory=tmp_path)._active_runs()
            assert name == "phone"
            assert library.lock_entries(plan) == [
                (list(b"/archive"), "delete"),
                (list(b"cloud:/inbox"), "read"),
            ]
        assert not stale.exists()

    @pytest.mark.parametrize(
        "record",
        [
            "{",
            "{}",
            "[1, []]",
            '["phone", [123]]',
            '["phone", [["/raw", "unknown"]]]',
            '["phone", [["/raw", "true"]]]',
            '["phone", [["/raw", 1]]]',
            '["phone", [["/raw", null]]]',
        ],
    )
    def test__read_record__rejects_invalid_active_locks(self, record: str) -> None:
        with pytest.raises(KeeperError, match="active lock record"):
            RunLocks._read_record(StringIO(record))

    def test__read_record__preserves_access_modes(self) -> None:
        record = StringIO('["phone", [["/in", false], ["/out", "publish"], ["/raw", true]]]')
        name, plan = RunLocks._read_record(record)
        assert name == "phone"
        assert library.lock_entries(plan) == [
            (list(b"/in"), "read"),
            (list(b"/out"), "publish"),
            (list(b"/raw"), "delete"),
        ]

    def test_chain__preserves_filename_and_reports_first_conflict(
        self, tmp_path: Path, copy_step: StepConfig
    ) -> None:
        name = os.fsdecode(b"Stra\xc3\x9fe-\xff")
        path = tmp_path / name
        active = replace(copy_step, source=Layout(path), delete_source=True)
        # Both paths overlap the active deletion. The plan publishes before it reads.
        proposed = replace(
            copy_step,
            source=Layout(path / "input"),
            destination=Layout(path.with_name(name.upper()) / "sub"),
        )
        locks = RunLocks(directory=tmp_path)
        with (
            locks.chain(name="active", steps=(active,)),
            pytest.raises(KeeperError, match="using an overlapping path") as error,
            locks.chain(name="proposed", steps=(proposed,)),
        ):
            pytest.fail("overlapping lock acquired")
        assert str(error.value).endswith(str(proposed.destination.path))

    def test__open_lock__refuses_symlink(self, tmp_path: Path) -> None:
        target = tmp_path / "existing"
        target.write_text("keep")
        alias = tmp_path / "alias"
        alias.symlink_to(target)
        with (
            pytest.raises(OSError, check=lambda exc: exc.errno == errno.ELOOP),
            RunLocks._open_lock(path=alias, create=True),
        ):
            pytest.fail("opened a symlink")
        assert target.read_text() == "keep"
