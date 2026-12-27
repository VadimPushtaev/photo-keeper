import hashlib
import logging
from collections.abc import Iterator
from contextlib import ExitStack
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.chain.run_result import RunResult
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.remote.archive_io import ArchiveIO
from photo_keeper.remote.archive_lookup import ArchiveLookup
from photo_keeper.remote.effects import attempt
from photo_keeper.remote.run import run_remote
from photo_keeper.remote.transfer_io import TransferIO
from tests.fake_rclone import FakeRclone
from tests.listing_helpers import listing


class TestArchiveLookup:
    def test_init(self, tmp_path: Path) -> None:
        (tmp_path / "2024").mkdir()
        (tmp_path / "drafts").mkdir()
        lookup = ArchiveLookup(Layout(tmp_path / "{year}"))
        (tmp_path / "2025").mkdir()
        assert lookup.root == tmp_path
        assert lookup.directories == [tmp_path / "2024"]

    def test_contains__caches_casefolded_filenames_per_directory(self, tmp_path: Path) -> None:
        lookup = ArchiveLookup(Layout(tmp_path))
        (tmp_path / "Straße.jpg").touch()
        assert lookup.contains(tmp_path / "STRASSE.JPG")
        (tmp_path / "new.jpg").touch()
        assert not lookup.contains(tmp_path / "new.jpg")
        assert ArchiveLookup(Layout(tmp_path)).contains(tmp_path / "new.jpg")


class TestArchiveIO:
    def test_init(self, tmp_path: Path, remote: FakeRclone, copy_step: StepConfig) -> None:
        link = tmp_path / "linked"
        link.symlink_to(tmp_path, target_is_directory=True)
        step = replace(copy_step, destination=Layout(link / "{year}"))
        with pytest.raises(KeeperError, match="destination symlink"):
            ArchiveIO(client=remote, step=step)

    def test_child(self, tmp_path: Path) -> None:
        assert ArchiveIO.child(tmp_path, b"trip/scene") == tmp_path / "trip/scene"

    def test_capture(self, monkeypatch: pytest.MonkeyPatch) -> None:
        file = Path("clip")
        monkeypatch.setattr(
            "photo_keeper.remote.archive_io.MediaReader.capture_year", lambda _: 2020
        )
        assert ArchiveIO.capture(file, False) == (2020, 1)  # noqa: FBT003 -- native positional ABI.
        metadata = Mock(capture_date=datetime(2019, 6, 1, tzinfo=UTC))
        monkeypatch.setattr("photo_keeper.remote.archive_io.MediaReader.read", lambda _: metadata)
        assert ArchiveIO.capture(file, True) == (2019, 6)  # noqa: FBT003 -- native positional ABI.

    def test_alternate(self, host: TransferIO, tmp_path: Path) -> None:
        assert host.alternate(tmp_path / "a.jpg", "abc") == tmp_path / "a--abc.jpg"

    def test_candidate_size(self, host: TransferIO, tmp_path: Path) -> None:
        file = tmp_path / "image"
        file.write_bytes(b"img")
        assert host.candidate_size(file) == 3
        assert host.candidate_size(tmp_path / "absent") is None

    def test_digest(self, host: TransferIO, tmp_path: Path) -> None:
        file = tmp_path / "image"
        file.write_bytes(b"img")
        assert host.digest(file, "sha256") == hashlib.sha256(b"img").hexdigest()

    def test_choose(self, host: TransferIO, tmp_path: Path) -> None:
        file = tmp_path / "image"
        file.write_bytes(b"img")
        assert host.choose(file, "3", "sha256", hashlib.sha256(b"img").hexdigest()) == (file, True)

    def test_publish(self, host: TransferIO, tmp_path: Path) -> None:
        file = tmp_path / "staged"
        file.write_bytes(b"img")
        target = tmp_path / "img.jpg"
        assert host.publish(
            target,
            target,
            file,
            "3",
            "sha256",
            hashlib.sha256(b"img").hexdigest(),
            "2025-01-01T00:00:00",
        ) == (target, False)
        assert target.read_bytes() == b"img"
        assert target.stat().st_mtime == datetime(2025, 1, 1, tzinfo=UTC).timestamp()


@pytest.fixture
def host(remote: FakeRclone, copy_step: StepConfig) -> Iterator[TransferIO]:
    with ExitStack() as stack:
        yield TransferIO(
            client=remote, step=copy_step, source="cloud:in", result=RunResult(), stack=stack
        )


class TestTransferIO:
    def test_init(self, host: TransferIO, copy_step: StepConfig) -> None:
        assert host.root == copy_step.destination.root
        assert host.directories == []

    def test_begin_batch(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        with caplog.at_level(logging.INFO):
            host.begin_batch([b"unknown", b"big"], ["-1", "2048"], 2, 3)
        assert host.staging.is_dir()
        assert "batch 2/3 (2 files, 2.0 KiB listed, 1 with unknown size)" in caplog.text
        assert "Largest listed file is big (2.0 KiB)" in caplog.text

    def test_end_batch(self, host: TransferIO) -> None:
        host.begin_batch([b"a"], ["1"], 1, 1)
        host.end_batch()
        assert not host.staging.exists()

    def test_staged(self, host: TransferIO) -> None:
        host.begin_batch([b"a"], ["1"], 1, 1)
        assert host.staged(b"a") == host.staging / "a"
        (host.staging / "a").symlink_to(host.root)
        with pytest.raises(KeeperError, match="symlink"):
            host.staged(b"a")

    def test_download(self, host: TransferIO, remote: FakeRclone) -> None:
        remote.add(path="a", data=b"img")
        host.begin_batch([b"a"], ["3"], 1, 1)
        host.download([b"a"])
        assert (host.staging / "a").read_bytes() == b"img"

    def test_copied(self, host: TransferIO) -> None:
        host.copied(b"a", Path("archive/a"), "1")
        assert host.result == RunResult(copied=1)

    def test_unchanged(self, host: TransferIO) -> None:
        host.unchanged(Path("a"), "2")
        assert host.result == RunResult(unchanged=1)

    def test_copy_error(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        host.copy_error(b"a", "checksum")
        assert host.result == RunResult(failed=1)
        assert "Cannot copy a: checksum" in caplog.text

    def test_batch_error(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        host.batch_error(KeeperError("partial"))
        assert "rclone batch reported an error: partial" in caplog.text

    def test_preview_copy(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        with caplog.at_level(logging.INFO):
            host.preview_copy(b"a", "3", Path("out/a"))
        assert host.result == RunResult(planned=1)
        assert "copy a (3 B) into out" in caplog.text

    def test_preview_capture(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        with caplog.at_level(logging.INFO):
            host.preview_capture(b"a", "3", "year")
        assert host.result == RunResult(planned=1)
        assert "check its capture year" in caplog.text

    def test_window(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        host.step = replace(
            host.step, window=(datetime(2024, 1, 1, tzinfo=UTC), datetime(2025, 1, 1, tzinfo=UTC))
        )
        with caplog.at_level(logging.INFO):
            host.window(2, 3, 1)
        assert "2 eligible, 3 outside, 1 without a modification time" in caplog.text

    def test_delete(self, host: TransferIO, remote: FakeRclone) -> None:
        remote.add(path="a")
        host.delete([b"a"])
        assert not remote.entries
        assert host.result == RunResult(source_deleted=1)

    def test_delete__failure_preserves_counters(
        self, host: TransferIO, remote: FakeRclone, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(
            remote, "delete_files", Mock(side_effect=KeeperError("permission denied"))
        )
        with pytest.raises(KeeperError, match="permission denied"):
            host.delete([b"a"])
        assert host.result == RunResult()

    def test_preview_delete(self, host: TransferIO, remote: FakeRclone) -> None:
        remote.add(path="a")
        host.preview_delete(b"a", Path("raw/a"))
        assert remote.entries
        assert host.result == RunResult(source_delete_planned=1)

    def test_verify_error(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        host.verify_error(b"a", "denied")
        assert host.result == RunResult(failed=1)
        assert "source cleanup of a: denied" in caplog.text

    def test_delete_error(self, host: TransferIO, caplog: pytest.LogCaptureFixture) -> None:
        host.delete_error("denied")
        assert host.result == RunResult(failed=1)
        assert "cleanup failed for cloud:in: denied" in caplog.text

    @pytest.mark.parametrize(
        ("size", "expected"),
        [(-1, "unknown size"), (1023, "1023 B"), (1024, "1.0 KiB"), (1536, "1.5 KiB")],
    )
    def test__format_size(self, size: int, expected: str) -> None:
        assert TransferIO._format_size(size) == expected


@pytest.mark.parametrize(
    ("error", "tag"), [(KeeperError("bad"), 1), (PermissionError(), 2), (KeyboardInterrupt(), 3)]
)
def test_attempt__preserves_original_exception(error: BaseException, tag: int) -> None:
    assert attempt(Mock(side_effect=error)) == (tag, error)


def test_attempt__success() -> None:
    assert attempt(str, 12) == (0, "12")


def test_run_remote__interrupt_entering_host_callback(
    remote: FakeRclone, copy_step: StepConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "photo_keeper.remote.effects.attempt", Mock(side_effect=KeyboardInterrupt("cancelled"))
    )
    entry = remote.add(path="a")
    with pytest.raises(KeyboardInterrupt, match="cancelled"):
        run_remote(
            step=copy_step,
            client=remote,
            source="cloud:in",
            result=RunResult(),
            batch_size=1,
            dry_run=True,
            listing=listing(entry),
        )
    assert not remote.downloads
