import os
import shutil
from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, BinaryIO
from unittest.mock import Mock

import pytest

from photo_keeper.chain.runner import ChainRunner
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.errors import KeeperError
from photo_keeper.local.cleanup import LocalCleanup
from photo_keeper.local.step_processor import LocalStepProcessor
from photo_keeper.media.media_info import MediaInfo
from photo_keeper.media.media_reader import MediaReader
from tests.listed_file import RemoteFile
from tests.listing_helpers import listing, presence

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing
from tests.fake_rclone import FakeRclone, FileMetadata


@pytest.fixture
def monthly(chain: ChainConfig, monkeypatch: pytest.MonkeyPatch) -> ChainConfig:
    monkeypatch.setattr(
        MediaReader, "read", lambda _: MediaInfo(capture_date=None, has_camera=False)
    )
    return replace(chain, sort_by_month=True)


def phone(chain: ChainConfig, year: int = 2025) -> Path:
    assert chain.destination is not None
    return chain.destination / f"{year:04d}/phone"


def raw_file(
    chain: ChainConfig,
    name: str = "picture.heic",
    data: bytes = b"original photo",
    *,
    year: int = 2025,
) -> Path:
    path = phone(chain, year) / "__raw__" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, (1752170400, 1752170400))  # July 2025 in UTC.
    return path


@pytest.mark.parametrize(
    ("name", "camera", "expected"),
    [
        ("photo.HEIC", False, "photo.HEIC"),
        ("photo.jpg", True, "photo.jpg"),
        ("download.JPEG", False, "pics/download.JPEG"),
        ("nested/download.jpg", False, "pics/nested/download.jpg"),
        ("screen.PNG", True, "screenshot/screen.PNG"),
        ("clip.MOV", False, "video/clip.MOV"),
        ("clip.mp4", False, "video/clip.mp4"),
        ("sidecar.xmp", False, "sidecar.xmp"),
        ("download.webp", False, "download.webp"),
    ],
)
def test_sort_classifies_and_preserves_original_bytes_and_mtime(  # noqa: PLR0913 -- fixtures and cases
    *,
    remote: FakeRclone,
    monthly: ChainConfig,
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    camera: bool,
    expected: str,
) -> None:
    raw = raw_file(monthly, name, b"unchanged bytes including motion video if present")
    monkeypatch.setattr(
        MediaReader, "read", lambda _: MediaInfo(capture_date=date(2025, 8, 31), has_camera=camera)
    )
    result = ChainRunner(client=remote).run(chain=monthly)
    dest = phone(monthly) / "08" / expected
    assert result.sorted == 1
    assert dest.read_bytes() == raw.read_bytes()
    assert dest.stat().st_mtime_ns == raw.stat().st_mtime_ns
    assert dest.stat().st_ino != raw.stat().st_ino
    repeat = ChainRunner(client=remote).run(chain=monthly)
    assert (repeat.sorted, repeat.sort_unchanged) == (0, 1)


@pytest.mark.parametrize("source", ["capture", "modified"])
def test_month_falls_back_to_utc_modified_date(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    raw_file(monthly, year=2024)
    metadata = date(2024, 3, 1) if source == "modified" else None
    reader = Mock(return_value=MediaInfo(capture_date=metadata, has_camera=False))
    monkeypatch.setattr(MediaReader, "read", reader)
    result = ChainRunner(client=remote).run(chain=replace(monthly, date_source=source))
    assert result.sorted == 1
    assert (phone(monthly, 2024) / "07/picture.heic").is_file()
    if source == "modified":
        reader.assert_not_called()


def test_jpeg_camera_flag_is_checked_in_modified_mode(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_file(monthly, "camera.jpg")
    monkeypatch.setattr(
        MediaReader, "read", lambda _: MediaInfo(capture_date=date(2019, 1, 1), has_camera=True)
    )
    ChainRunner(client=remote).run(chain=replace(monthly, date_source="modified"))
    assert (phone(monthly) / "07/camera.jpg").is_file()


def test_month_conflict_keeps_both_distinct_files(remote: FakeRclone, monthly: ChainConfig) -> None:
    raw = raw_file(monthly)
    existing = phone(monthly) / "07/picture.heic"
    existing.parent.mkdir()
    existing.write_bytes(b"other")
    assert ChainRunner(client=remote).run(chain=monthly).sorted == 1
    (alternate,) = existing.parent.glob("picture--*.heic")
    assert alternate.read_bytes() == raw.read_bytes()
    assert existing.read_bytes() == b"other"
    assert ChainRunner(client=remote).run(chain=monthly).sorted == 0


def test_archive_symlink_is_not_followed(
    remote: FakeRclone, monthly: ChainConfig, tmp_path: Path
) -> None:
    raw = raw_file(monthly)
    outside = tmp_path / "outside"
    outside.mkdir()
    (phone(monthly) / "07").symlink_to(outside)
    result = ChainRunner(client=remote).run(chain=replace(monthly, delete=DeletionConfig(raw=True)))
    assert result.failed == 1
    assert raw.exists()
    assert list(outside.iterdir()) == []


def test_raw_symlinks_are_skipped(remote: FakeRclone, monthly: ChainConfig, tmp_path: Path) -> None:
    raw = raw_file(monthly)
    (raw.parent / "another.heic").symlink_to(raw)
    folder = tmp_path / "private"
    folder.mkdir()
    (folder / "outside.heic").write_bytes(b"elsewhere")
    (raw.parent / "folder").symlink_to(folder)
    assert ChainRunner(client=remote).run(chain=monthly).sorted == 1
    assert list((phone(monthly) / "07").iterdir()) == [phone(monthly) / "07/picture.heic"]


def test_changed_input_does_not_publish_or_delete(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = raw_file(monthly)
    original = shutil.copyfileobj

    def change_before_copy(src: BinaryIO, dest: BinaryIO, length: int) -> None:
        raw.write_bytes(b"new raw content")
        original(src, dest, length)

    monkeypatch.setattr(shutil, "copyfileobj", change_before_copy)
    result = ChainRunner(client=remote).run(chain=replace(monthly, delete=DeletionConfig(raw=True)))
    assert result.failed == 1
    assert raw.read_bytes() == b"new raw content"
    assert not list((phone(monthly) / "07").iterdir())


@pytest.mark.parametrize(
    ("delete", "source_left", "raw_left"),
    [
        (DeletionConfig(), True, True),
        (DeletionConfig(source=True), False, True),
        (DeletionConfig(raw=True), True, True),
        (DeletionConfig(source=True, raw=True, archive=True), False, False),
    ],
)
def test_cleanup_flags_are_independent_and_archive_is_terminal(
    *,
    remote: FakeRclone,
    monthly: ChainConfig,
    delete: DeletionConfig,
    source_left: bool,
    raw_left: bool,
) -> None:
    remote.add(path="image.heic", data=b"media")
    monthly = replace(monthly, delete=delete)
    result = ChainRunner(client=remote).run(chain=monthly)
    phone_dir = phone(monthly)
    assert result.failed == 0
    assert (result.copied, result.sorted) == (1, 1)
    assert result.source_deleted == int(not source_left)
    assert result.raw_deleted == int(not raw_left)
    assert (phone_dir / "06/__raw__/image.heic").exists() is False
    assert (phone_dir / "__raw__/image.heic").exists() == raw_left
    assert bool(remote.entries) is source_left
    archive = phone_dir / "06/image.heic"
    assert archive.read_bytes() == b"media"
    again = ChainRunner(client=remote).run(chain=monthly)
    assert again.sorted == 0
    assert archive.read_bytes() == b"media"


def test_raw_is_terminal_if_month_sort_is_disabled(remote: FakeRclone, chain: ChainConfig) -> None:
    remote.add(path="picture.heic", data=b"photo")
    chain = replace(chain, delete=DeletionConfig(source=True, raw=True, archive=True))
    result = ChainRunner(client=remote).run(chain=chain)
    assert result.source_deleted == 1
    assert result.raw_deleted == 0
    assert (phone(chain) / "__raw__/picture.heic").read_bytes() == b"photo"


def test_dry_run_only_plans_actions_whose_prerequisites_currently_exist(
    remote: FakeRclone, monthly: ChainConfig
) -> None:
    original = raw_file(monthly, "image.heic", b"media")
    copy = raw_file(monthly, "source-absent.heic", b"other")
    ChainRunner(client=remote).run(chain=monthly)
    remote.add(path="image.heic", data=b"media")
    pending = raw_file(monthly, "month-absent.heic", b"new")
    remote.add(path="raw-absent.heic", data=b"download")
    monthly = replace(monthly, delete=DeletionConfig(source=True, raw=True, archive=True))
    preview = ChainRunner(client=remote).run(chain=monthly, dry_run=True)
    assert (preview.planned, preview.sort_planned) == (1, 1)
    assert (preview.source_delete_planned, preview.raw_delete_planned) == (1, 1)
    assert (preview.source_deleted, preview.raw_deleted, preview.sorted) == (0, 0, 0)
    assert all(path.exists() for path in (original, copy, pending))
    assert not (phone(monthly) / "07/month-absent.heic").exists()
    assert not remote.downloads
    assert not remote.removed


@pytest.mark.parametrize("reason", ["same name", "same bytes", "unknown checksum", "unknown size"])
def test_run__local_cleanup_retains_uncertain_or_present_upstream_files(
    remote: FakeRclone, monthly: ChainConfig, reason: str
) -> None:
    raw = raw_file(monthly, data=b"media")
    copy_step, organize_step = monthly.resolved_steps()
    processor = LocalStepProcessor(step=organize_step)
    (sorted_copy,) = processor.run(sources=copy_step.outputs, dry_run=False).copies
    options: dict[str, tuple[str, bytes, FileMetadata]] = {
        "same name": ("picture.heic", b"different", {}),
        "same bytes": ("other.heic", b"media", {}),
        "unknown checksum": ("other.heic", b"maybe", {"checksum": None}),
        "unknown size": ("other.heic", b"maybe", {"size": -1}),
    }
    name, content, kwargs = options[reason]
    entry = remote.add(path=name, data=content, **kwargs)
    assert LocalCleanup(client=remote, upstream=presence(entry)).run(
        copies=[sorted_copy], dry_run=False
    ) == (
        0,
        0,
        0,
    )
    assert raw.exists()


@pytest.mark.parametrize("side", ["raw", "archive"])
def test_raw_cleanup_requires_fresh_matching_contents(
    remote: FakeRclone, monthly: ChainConfig, side: str
) -> None:
    raw_file(monthly, data=b"backup")
    copy_step, organize_step = monthly.resolved_steps()
    processor = LocalStepProcessor(step=organize_step)
    (sorted_copy,) = processor.run(sources=copy_step.outputs, dry_run=False).copies
    getattr(sorted_copy, side).write_bytes(b"edited")
    assert LocalCleanup(client=remote, upstream=presence()).run(
        copies=[sorted_copy], dry_run=False
    ) == (
        0,
        0,
        1,
    )
    assert sorted_copy.raw.exists()
    assert sorted_copy.archive.exists()


@pytest.mark.parametrize("changed", ["local", "remote"])
def test_cloud_cleanup_checks_fresh_listing_against_output(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    remote.add(path="photo.heic", data=b"media")
    list_files = remote.list_files
    raw = phone(monthly) / "__raw__/photo.heic"

    def fresh_list(*, source: str, recursive: bool) -> "Listing":
        if raw.is_file():
            if changed == "local":
                raw.write_bytes(b"other")
            else:
                remote.entries.clear()
                remote.add(path="photo.heic", data=b"newer")
        return list_files(source=source, recursive=recursive)

    monkeypatch.setattr(remote, "list_files", fresh_list)
    result = ChainRunner(client=remote).run(
        chain=replace(monthly, delete=DeletionConfig(source=True))
    )
    assert result.failed == 0
    assert result.source_deleted == 0
    assert remote.entries
    assert not remote.removed
    assert raw.read_bytes() == (b"other" if changed == "local" else b"media")


def test_cloud_cleanup_does_not_act_on_hashless_source(
    remote: FakeRclone, monthly: ChainConfig
) -> None:
    remote.add(path="photo.heic", data=b"media", checksum=None)
    result = ChainRunner(client=remote).run(
        chain=replace(monthly, delete=DeletionConfig(source=True, raw=True))
    )
    assert result.failed == 0
    assert result.source_deleted == result.raw_deleted == 0
    assert remote.entries


def test_cloud_cleanup_batches_only_checksum_matches(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    for index in range(3):
        remote.add(path=f"{index}.heic", data=f"media {index}".encode())
    unverified = remote.add(path="unverified.heic", data=b"other", checksum=None)
    delete = Mock(wraps=remote.delete_files)
    monkeypatch.setattr(remote, "delete_files", delete)
    result = ChainRunner(client=remote, batch_size=2).run(
        chain=replace(monthly, delete=DeletionConfig(source=True))
    )
    assert result.source_deleted == 3
    assert [call.kwargs["paths"] for call in delete.call_args_list] == [
        [Path("0.heic"), Path("1.heic")],
        [Path("2.heic")],
    ]
    assert remote.entries == [unverified]


def test_cloud_cleanup_failure_stops_further_deletes(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    remote.add(path="photo.heic", data=b"media")
    remote.add(path="next.heic", data=b"other")
    delete = Mock(side_effect=KeeperError("rclone error"))
    monkeypatch.setattr(remote, "delete_files", delete)
    result = ChainRunner(client=remote, batch_size=1).run(
        chain=replace(monthly, delete=DeletionConfig(source=True, raw=True))
    )
    assert result.failed == 1
    assert result.source_deleted == result.raw_deleted == 0
    delete.assert_called_once_with(source=monthly.source, paths=[Path("photo.heic")])
    assert (phone(monthly) / "__raw__/photo.heic").is_file()
    assert (phone(monthly) / "__raw__/next.heic").is_file()


def test_cleanup_uses_fresh_listing_before_removing_from_raw(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = raw_file(monthly, data=b"media")
    entry = RemoteFile(
        path=Path("picture.heic"), size=5, modified=datetime(2025, 7, 10, tzinfo=UTC), checksum=None
    )
    listings = Mock(side_effect=[listing(), listing(entry)])
    monkeypatch.setattr(remote, "list_files", listings)
    result = ChainRunner(client=remote).run(chain=replace(monthly, delete=DeletionConfig(raw=True)))
    assert result.sorted == 1
    assert result.raw_deleted == 0
    assert raw.exists()


def test_raw_cleanup_accepts_same_size_when_checksums_prove_it_is_a_different_object(
    remote: FakeRclone, monthly: ChainConfig
) -> None:
    raw_file(monthly, data=b"media")
    copy_step, organize_step = monthly.resolved_steps()
    processor = LocalStepProcessor(step=organize_step)
    (sorted_copy,) = processor.run(sources=copy_step.outputs, dry_run=False).copies
    other = remote.add(path="other.heic", data=b"other", checksum=("md5", "1" * 32))
    assert LocalCleanup(client=remote, upstream=presence(other)).run(
        copies=[sorted_copy], dry_run=False
    ) == (
        1,
        0,
        0,
    )


def test_cleanup_rechecks_raw_even_when_the_original_copy_phase_fails(
    remote: FakeRclone, monthly: ChainConfig, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw_file(monthly)
    remote.add(path="different.heic")
    monkeypatch.setattr(remote, "download_batch", Mock(side_effect=KeeperError("download error")))
    result = ChainRunner(client=remote).run(
        chain=replace(monthly, delete=DeletionConfig(source=True))
    )
    assert result.failed == 1
    assert not remote.removed
