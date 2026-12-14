import hashlib
from pathlib import Path

import pytest

from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Folder, Layout
from photo_keeper.local.cleanup import LocalCleanup
from photo_keeper.local.file_scanner import LocalFileScanner
from photo_keeper.local.local_file import LocalFile
from photo_keeper.local.sorted_copy import SortedCopy
from photo_keeper.local.step_processor import LocalStepProcessor
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage
from tests.fake_rclone import FakeRclone


def test_relative__starts_at_the_matched_folder(tmp_path: Path) -> None:
    layout = Layout(tmp_path / "{year}")
    folder = Folder(tmp_path / "2024", year=2024)
    item = LocalFile(layout=layout, folder=folder, path=folder.path / "trip/mountain.jpg")
    assert item.relative == Path("trip/mountain.jpg")


class TestLocalCleanup:
    def test_init(self, tmp_path: Path, remote: FakeRclone) -> None:
        entries = [remote.add(path="DCIM/PHOTO.JPG")]
        cleanup = LocalCleanup(client=remote, upstream=entries)
        entries.clear()
        assert cleanup.upstream.contains(
            path=tmp_path / "photo.jpg",
            relative=Path("dcim/photo.jpg"),
            size=1,
            checksum=("sha256", "0" * 64),
        )


class TestLocalFileScanner:
    def test_files__nested_route_owns_its_files(self, tmp_path: Path) -> None:
        inbox = Layout(tmp_path)
        videos = Layout(tmp_path / "videos")
        videos.path.mkdir()
        (videos.path / "scene.mov").touch()
        (tmp_path / ".photo-keeper.lock").touch()
        (tmp_path / "cover.jpg").touch()
        (tmp_path / "link.jpg").symlink_to(tmp_path / "cover.jpg")
        scanner = LocalFileScanner(layouts=(inbox, videos), recursive=True)
        files = list(scanner.files())
        assert sorted((item.layout.path, item.relative) for item in files) == [
            (tmp_path, Path("cover.jpg")),
            (videos.path, Path("scene.mov")),
        ]

    def test_snapshot__records_relative_path_size_and_checksum(self, tmp_path: Path) -> None:
        folder = tmp_path / "2024"
        folder.mkdir()
        (folder / "a.jpg").write_bytes(b"xyz")
        scanner = LocalFileScanner(layouts=(Layout(tmp_path / "{year}"),), recursive=False)
        assert list(scanner.snapshot()) == [
            RemoteFile(
                path=Path("a.jpg"),
                size=3,
                modified=None,
                checksum=("sha256", hashlib.sha256(b"xyz").hexdigest()),
            )
        ]

    def test__ignore_missing__propagates_other_walk_errors(self) -> None:
        assert LocalFileScanner._ignore_missing(FileNotFoundError()) is None
        error = PermissionError("directory denied")
        with pytest.raises(PermissionError) as caught:
            LocalFileScanner._ignore_missing(error)
        assert caught.value is error


class TestLocalStepProcessor:
    @pytest.mark.parametrize("dry_run", [True, False])
    def test_run__copies_or_previews_nested_source(self, *, tmp_path: Path, dry_run: bool) -> None:
        source = Layout(tmp_path / "input")
        target = Layout(tmp_path / "out")
        raw = source.path / "trip/a.jpg"
        raw.parent.mkdir(parents=True)
        raw.write_bytes(b"abc")
        step = StepConfig(kind="copy", source=source, destination=target)
        result = LocalStepProcessor(step=step).run(sources=(source,), dry_run=dry_run)
        archived = target.path / "trip/a.jpg"
        assert result.failed == result.unchanged == 0
        if dry_run:
            assert (result.planned, result.sorted, result.copies) == (1, 0, [])
            assert not target.path.exists()
        else:
            assert (result.planned, result.sorted) == (0, 1)
            assert [(copy.raw, copy.archive) for copy in result.copies] == [(raw, archived)]
            assert archived.read_bytes() == b"abc"
        assert raw.read_bytes() == b"abc"

    def test__destination__routes_video_using_source_folder_date(self, tmp_path: Path) -> None:
        layout = Layout(tmp_path / "{year}/{month}")
        folder = Folder(tmp_path / "2020/09", year=2020, month=9)
        item = LocalFile(layout=layout, folder=folder, path=folder.path / "trip/clip.MOV")
        out = Layout(tmp_path / "archive/{year}/{month}")
        video = Layout(out.path / "video")
        step = StepConfig(
            kind="organize",
            source=layout,
            destination=out,
            date_source="modified",
            routes=(("video", video),),
        )
        assert LocalStepProcessor(step=step)._destination(item=item, modified=0) == (
            video,
            tmp_path / "archive/2020/09/video/trip/clip.MOV",
        )

    def test__copy_original__refuses_changed_source_and_removes_staging(
        self, tmp_path: Path
    ) -> None:
        raw = tmp_path / "input.jpg"
        raw.write_bytes(b"new")
        archive = tmp_path / "out" / raw.name
        copy = SortedCopy(
            raw=raw,
            relative=Path(raw.name),
            archive=archive,
            size=3,
            digest=hashlib.sha256(b"old").hexdigest(),
            raw_root=tmp_path,
            archive_root=tmp_path,
        )
        step = StepConfig(kind="copy", source=Layout(tmp_path), destination=Layout(archive.parent))
        publisher = FilePublisher(root=tmp_path, storage=LocalStorage())
        with pytest.raises(KeeperError, match="failed verification"):
            LocalStepProcessor(step=step)._copy_original(copy=copy, mtime_ns=0, publisher=publisher)
        assert list(archive.parent.iterdir()) == []
        assert raw.read_bytes() == b"new"
