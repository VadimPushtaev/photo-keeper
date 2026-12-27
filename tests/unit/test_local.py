import hashlib
from pathlib import Path

import pytest

from photo_keeper.bindings.library import library
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.local.cleanup import LocalCleanup
from photo_keeper.local.file_scanner import LocalFileScanner
from photo_keeper.local.sorted_copy import SortedCopy
from photo_keeper.local.step_processor import LocalStepProcessor
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage
from tests.fake_rclone import FakeRclone
from tests.listing_helpers import contains, presence


def test_destination__inherits_year_zero_and_falls_back_to_file_month(tmp_path: Path) -> None:
    layout = Layout(tmp_path / "{year}")
    raw = tmp_path / "0000/trip/mountain.jpg"
    raw.parent.mkdir(parents=True)
    raw.touch()
    (item,) = LocalFileScanner(layouts=(layout,), recursive=True).files()
    output = Layout(tmp_path / "archive/{year}/{month}")
    assert item.destination(output=output, year=2025, month=6) == (
        tmp_path / "archive/0000/06/trip/mountain.jpg"
    )


class TestLocalCleanup:
    def test_init(self, remote: FakeRclone) -> None:
        entries = [remote.add(path="DCIM/PHOTO.JPG")]
        cleanup = LocalCleanup(client=remote, upstream=presence(*entries))
        entries.clear()
        assert contains(cleanup.upstream, b"dcim/photo.jpg".hex(), "1")

    @pytest.mark.parametrize(("data", "expected"), [(b"abc", True), (b"xyz", False)])
    def test__present__reads_a_different_hash_algorithm(
        self, *, tmp_path: Path, remote: FakeRclone, data: bytes, expected: bool
    ) -> None:
        earlier = remote.add(
            path="old.jpg",
            size=3,
            checksum=("sha1", hashlib.sha1(data, usedforsecurity=False).hexdigest()),
        )
        local = tmp_path / "renamed.jpg"
        local.write_bytes(b"abc")
        copy = SortedCopy(
            raw=local,
            relative=Path(local.name),
            archive=tmp_path / "out" / local.name,
            size=3,
            digest=hashlib.sha256(b"abc").hexdigest(),
            raw_root=tmp_path,
            archive_root=tmp_path / "out",
        )
        cleanup = LocalCleanup(client=remote, upstream=presence(earlier))
        assert cleanup._present(copy) is expected
        local.unlink()
        with pytest.raises(FileNotFoundError):
            cleanup._present(copy)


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
        assert sorted((item.path, item.relative) for item in files) == [
            (tmp_path / "cover.jpg", Path("cover.jpg")),
            (videos.path / "scene.mov", Path("scene.mov")),
        ]

    def test_files__relative_layout_with_a_nested_route(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.chdir(tmp_path)
        route = Path("nested/video")
        route.mkdir(parents=True)
        (route / "clip.mov").touch()
        scanner = LocalFileScanner(layouts=(Layout(Path()), Layout(route)), recursive=True)
        (item,) = scanner.files()
        assert (item.root, item.relative, item.path) == (
            Path("nested"),
            Path("clip.mov"),
            route / "clip.mov",
        )

    def test_files__no_sources(self) -> None:
        assert list(LocalFileScanner(layouts=(), recursive=True).files()) == []

    def test_files__last_matching_layout_supplies_the_date(self, tmp_path: Path) -> None:
        dated = Layout(tmp_path / "{year}")
        literal = Layout(tmp_path / "2024")
        literal.path.mkdir()
        (literal.path / "one.jpg").touch()
        output = Layout(tmp_path / "archive/{year}")
        for layouts, expected in (((dated, literal), "1999"), ((literal, dated), "2024")):
            (item,) = LocalFileScanner(layouts=layouts, recursive=False).files()
            assert item.root == layouts[-1].root
            assert item.destination(output=output, year=1999, month=3) == (
                tmp_path / "archive" / expected / "one.jpg"
            )

    def test__snapshot_rows__reads_content_when_consumed(self, tmp_path: Path) -> None:
        file = tmp_path / "example.jpg"
        file.write_bytes(b"first")
        scanner = LocalFileScanner(layouts=(Layout(tmp_path),), recursive=False)
        rows = scanner._snapshot_rows()
        file.write_bytes(b"updated")
        (row,) = rows
        assert row["size"] == len(b"updated")
        assert row["checksum"] == ["sha256", hashlib.sha256(b"updated").hexdigest()]

    def test_snapshot__records_relative_path_size_and_checksum(self, tmp_path: Path) -> None:
        folder = tmp_path / "2024"
        folder.mkdir()
        (folder / "a.jpg").write_bytes(b"xyz")
        scanner = LocalFileScanner(layouts=(Layout(tmp_path / "{year}"),), recursive=False)
        index = library.upstream_index([scanner.snapshot()])
        assert contains(index, b"a.jpg".hex(), "0")
        assert contains(index, "", "3", ("sha256", hashlib.sha256(b"xyz").hexdigest()))
        assert not contains(index, "", "3", ("sha256", "different"))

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
        raw = tmp_path / "2020/09/trip/clip.MOV"
        raw.parent.mkdir(parents=True)
        raw.touch()
        (item,) = LocalFileScanner(layouts=(layout,), recursive=True).files()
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
