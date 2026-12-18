import logging
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.chain.run_result import RunResult
from photo_keeper.config.modified_window import ModifiedWindow
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Folder, Layout
from photo_keeper.remote.archive import RemoteArchive
from photo_keeper.remote.archive_lookup import ArchiveLookup
from photo_keeper.remote.cleanup import RemoteCleanup
from photo_keeper.remote.step_processor import RemoteStepProcessor
from tests.fake_rclone import FakeRclone


class TestArchiveLookup:
    def test_init(self, tmp_path: Path) -> None:
        (tmp_path / "2024").mkdir()
        (tmp_path / "drafts").mkdir()
        lookup = ArchiveLookup(Layout(tmp_path / "{year}"))
        (tmp_path / "2025").mkdir()
        assert lookup.root == tmp_path
        assert lookup.folders == [Folder(tmp_path / "2024", year=2024)]

    def test_contains__caches_casefolded_filenames_per_directory(self, tmp_path: Path) -> None:
        lookup = ArchiveLookup(Layout(tmp_path))
        (tmp_path / "Straße.jpg").touch()
        assert lookup.contains(tmp_path / "STRASSE.JPG")
        (tmp_path / "new.jpg").touch()
        assert not lookup.contains(tmp_path / "new.jpg")
        assert ArchiveLookup(Layout(tmp_path)).contains(tmp_path / "new.jpg")


class TestRemoteArchive:
    def test_init(self, tmp_path: Path, remote: FakeRclone, copy_step: StepConfig) -> None:
        link = tmp_path / "linked"
        link.symlink_to(tmp_path, target_is_directory=True)
        step = replace(copy_step, destination=Layout(link / "{year}"))
        with pytest.raises(KeeperError, match="destination symlink"):
            RemoteArchive(client=remote, step=step)

    def test_target__uses_remote_modification_date(
        self, tmp_path: Path, remote: FakeRclone, copy_step: StepConfig
    ) -> None:
        entry = remote.add(path="trip/scene.mov")
        layout = Layout(tmp_path / "{year}/{month}")
        archive = RemoteArchive(client=remote, step=replace(copy_step, destination=layout))
        assert archive.target(entry=entry, path=tmp_path / "unused") == (
            tmp_path / "2025/06/trip/scene.mov"
        )

    def test_find_existing__requires_matching_content(
        self, tmp_path: Path, remote: FakeRclone, copy_step: StepConfig
    ) -> None:
        entry = remote.add(path="photo.jpg", data=b"new")
        path = tmp_path / "2025/raw/photo.jpg"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"old")
        archive = RemoteArchive(client=remote, step=copy_step)
        assert archive.find_existing(entry) is None
        path.write_bytes(b"new")
        assert archive.find_existing(entry) == path

    def test_publish__checks_checksum_before_writing(
        self, tmp_path: Path, remote: FakeRclone, copy_step: StepConfig
    ) -> None:
        entry = remote.add(path="photo.jpg", data=b"new")
        staged = tmp_path / "staged"
        staged.write_bytes(b"bad")
        archive = RemoteArchive(client=remote, step=copy_step)
        with pytest.raises(KeeperError, match="checksum verification"):
            archive.publish(entry=entry, staged=staged)
        assert not (tmp_path / "2025").exists()
        staged.write_bytes(b"new")
        target = tmp_path / "2025/raw/photo.jpg"
        assert archive.publish(entry=entry, staged=staged) == (target, False, 3)
        assert target.read_bytes() == b"new"


class TestRemoteStepProcessor:
    def test_run__preview_returns_the_full_listing(
        self, tmp_path: Path, copy_step: StepConfig, remote: FakeRclone
    ) -> None:
        window = ModifiedWindow(
            modified_from=datetime(2025, 1, 1, tzinfo=UTC),
            modified_before=datetime(2026, 1, 1, tzinfo=UTC),
        )
        step = replace(copy_step, window=window)
        assert isinstance(step.source, str)
        included = remote.add(path="known.jpg")
        missing = remote.add(path="undated.jpg", modified=None)
        processor = RemoteStepProcessor(client=remote, step=step, batch_size=2)
        result = RunResult()
        assert processor.run(source=step.source, result=result, dry_run=True) == [included, missing]
        assert result == RunResult(planned=1)
        assert remote.downloads == []
        assert not (tmp_path / "2025").exists()

    def test__copy_batch__failed_transfer_still_publishes_verified_members(
        self, tmp_path: Path, copy_step: StepConfig, remote: FakeRclone
    ) -> None:
        assert isinstance(copy_step.source, str)
        good = remote.add(path="good.jpg", data=b"good")
        bad = remote.add(path="bad.jpg", data=b"bad", checksum=None)
        remote.payloads[bad.path] = OSError("transfer interrupted")
        processor = RemoteStepProcessor(client=remote, step=copy_step, batch_size=2)
        result = RunResult()
        processor._copy_batch(
            archive=RemoteArchive(client=remote, step=copy_step),
            source=copy_step.source,
            entries=(good, bad),
            result=result,
        )
        assert result == RunResult(copied=1, failed=1)
        assert (tmp_path / "2025/raw/good.jpg").read_bytes() == b"good"
        assert not (tmp_path / "2025/raw/bad.jpg").exists()
        assert not list(tmp_path.glob(".photo-keeper-*"))

    def test__log_batch__reports_known_total_and_unknown_count(
        self, remote: FakeRclone, copy_step: StepConfig, caplog: pytest.LogCaptureFixture
    ) -> None:
        known = remote.add(path="large.mov", size=2048)
        unknown = remote.add(path="other.mov", size=-1)
        processor = RemoteStepProcessor(client=remote, step=copy_step, batch_size=2)
        with caplog.at_level(logging.INFO):
            processor._log_batch(entries=(unknown, known), number=2, count=3)
        assert "batch 2/3 (2 files, 2.0 KiB listed, 1 with unknown size)" in caplog.text
        assert "Largest listed file is large.mov (2.0 KiB)" in caplog.text

    @pytest.mark.parametrize(
        ("size", "expected"),
        [(-1, "unknown size"), (1023, "1023 B"), (1024, "1.0 KiB"), (1536, "1.5 KiB")],
    )
    def test__format_size(self, size: int, expected: str) -> None:
        assert RemoteStepProcessor._format_size(size) == expected


class TestRemoteCleanup:
    def test_run__deletes_only_verified_files_absent_upstream(
        self, remote: FakeRclone, tmp_path: Path, copy_step: StepConfig
    ) -> None:
        assert isinstance(copy_step.source, str)
        ready = remote.add(path="ready.jpg", data=b"new")
        held = remote.add(path="held.jpg", data=b"old")
        missing = remote.add(path="no-copy.jpg")
        unverified = remote.add(path="no-hash.jpg", data=b"same bytes", checksum=None)
        folder = tmp_path / "2025/raw"
        folder.mkdir(parents=True)
        (folder / ready.path).write_bytes(b"new")
        (folder / held.path).write_bytes(b"old")
        (folder / unverified.path).write_bytes(b"same bytes")
        cleanup = RemoteCleanup(client=remote, step=copy_step, batch_size=2)
        result = RunResult()
        cleanup.run(
            source=copy_step.source,
            entries=[ready, held, missing, unverified],
            result=result,
            dry_run=False,
            upstream=[held],
        )
        assert result == RunResult(source_deleted=1)
        assert remote.removed == [ready.path]
        assert remote.entries == [held, missing, unverified]

    def test__delete_batch__failure_does_not_count_deletions(
        self, copy_step: StepConfig, remote: FakeRclone, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert isinstance(copy_step.source, str)
        delete = Mock(side_effect=KeeperError("permission denied"))
        monkeypatch.setattr(remote, "delete_files", delete)
        paths = [Path("a.jpg"), Path("b.jpg")]
        result = RunResult(source_deleted=3)
        cleanup = RemoteCleanup(client=remote, step=copy_step, batch_size=2)
        assert not cleanup._delete_batch(source=copy_step.source, paths=paths, result=result)
        assert result == RunResult(source_deleted=3, failed=1)
        delete.assert_called_once_with(source=copy_step.source, paths=paths)
