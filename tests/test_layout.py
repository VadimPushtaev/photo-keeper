import errno
import json
import os
import pickle
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from copy import copy
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from typing import Never
from unittest.mock import Mock

import pytest

from photo_keeper.bindings.library import library
from photo_keeper.errors import KeeperError
from photo_keeper.json_value import JsonValue
from photo_keeper.layout import Folder, Layout

from .tagged_layout import TaggedLayout


def test_native_template_preserves_posix_names_and_integer_precision() -> None:
    name = os.fsdecode(b"\xff\\u00df")
    layout = Layout(Path("//Straße") / name / "{year}/{month}")
    assert layout.root == Path("//Straße") / name
    assert layout.fields == {"{month}", "{year}"}
    assert layout.render(10**30, -1) == layout.root / str(10**30) / "-1"
    assert layout.overlaps(Layout(Path("/STRASSE") / name / "0000/12/file"))
    assert not layout.overlaps(Layout(layout.root / "２０２５/12"))
    assert not layout.overlaps(Layout(layout.root / "2_24/12"))
    assert Layout(Path("µ/{year}")).overlaps(Layout(Path("Μ/2024")))
    unencodable = Layout(Path("\ud800/{year}"))
    assert unencodable.render(7, 1) == Path("\ud800/0007")
    assert Layout(Path("/")).root == Path("/")
    assert Layout(Path("relative/{year}"), base=Path()).root == Path()


def test_folder_list_preserves_base_and_skips_symlinks_on_another_thread(tmp_path: Path) -> None:
    layout = Layout(tmp_path / "nested/{year}/{month}/raw", base=tmp_path)
    for year in ("0000", "0001"):
        (tmp_path / "nested" / year / "01/raw").mkdir(parents=True)
    (tmp_path / "nested/0_01/01/raw").mkdir(parents=True)
    (tmp_path / "nested/0002").symlink_to(tmp_path / "nested/0000")
    (tmp_path / "nested/0000/01/raw-link").symlink_to(tmp_path / "nested/0000/01/raw")

    with ThreadPoolExecutor(max_workers=1) as pool:
        folders = pool.submit(layout.folders).result()
    assert isinstance(folders, list)
    assert set(folders) == {
        Folder(tmp_path / "nested/0000/01/raw", 0, 1),
        Folder(tmp_path / "nested/0001/01/raw", 1, 1),
    }
    assert Layout(layout.path.with_name("raw-link"), base=tmp_path).folders() == []


def test_folder_record_from_lean_preserves_python_value_api(tmp_path: Path) -> None:
    layout = Layout(tmp_path / "{month}")
    (tmp_path / "07").mkdir()
    (row,) = layout.folders()
    assert type(row) is Folder
    assert row == Folder(path=tmp_path / "07", month=7)
    assert row.year is None
    assert isinstance(row.path, Path)
    assert replace(row, month=None) == Folder(tmp_path / "07")
    assert pickle.loads(pickle.dumps(row)) == row
    assert {row: True}[Folder(tmp_path / "07", month=7)]
    with pytest.raises(FrozenInstanceError):
        row.year = 2026  # type: ignore[misc]  # Exercise runtime immutability.


def test_old_folder_dataclass_pickle_loads_as_lean_record() -> None:
    # Saved by the handwritten photo_keeper.layout.Folder before this migration.
    legacy = (
        b"ccopy_reg\n_reconstructor\np0\n(cphoto_keeper.layout\nFolder\np1\n"
        b"c__builtin__\nobject\np2\nNtp3\nRp4\n(dp5\nVpath\np6\n"
        b"cpathlib\nPosixPath\np7\n(Varchive\np8\ntp9\nRp10\nsVyear\np11\n"
        b"I2025\nsVmonth\np12\nNsb."
    )
    restored = pickle.loads(legacy)
    assert type(restored) is Folder
    assert restored == Folder(Path("archive"), 2025)


def test_folder_search_returns_all_matches_after_a_long_literal_prefix(tmp_path: Path) -> None:
    parent = tmp_path.joinpath(*(["x"] * 97))
    (parent / "2024").mkdir(parents=True)
    (parent / "2025").mkdir()
    layout = Layout(parent / "{year}", base=tmp_path)
    folders = sorted(layout.folders(), key=lambda folder: folder.path)
    assert [folder.year for folder in folders] == [2024, 2025]


def test_folder_search_validates_root_at_call_time(tmp_path: Path) -> None:
    link = tmp_path / "alias"
    link.symlink_to(tmp_path)
    with pytest.raises(KeeperError, match="symlink"):
        Layout(link / "{year}").folders()


def test_folders__returns_a_snapshot(tmp_path: Path) -> None:
    layout = Layout(tmp_path / "{year}")
    (tmp_path / "2024").mkdir()
    first = layout.folders()
    (tmp_path / "2025").mkdir()
    assert first == [Folder(tmp_path / "2024", 2024)]
    assert set(layout.folders()) == {*first, Folder(tmp_path / "2025", 2025)}


@pytest.mark.parametrize("name", ["bad\x00name", "bad\ud800name"])
def test_folder_walk_treats_invalid_literal_as_absent(tmp_path: Path, name: str) -> None:
    assert Layout(tmp_path / name).folders() == []


def test_public_layout_uses_compiled_rules_and_preserves_value_protocols(tmp_path: Path) -> None:
    assert library.path.name == "libPhotoKeeper.so"
    assert library.path.is_file()
    template = tmp_path / "{year}/{month}"
    layout = Layout(path=template)
    assert layout.root == tmp_path  # Materialize the native handle before pickling.
    assert pickle.loads(pickle.dumps(layout)).root == tmp_path
    assert pickle.loads(pickle.dumps(layout)) == layout
    assert {layout: True}[Layout(template)] is True
    assert replace(layout, base=tmp_path) == Layout(template, tmp_path)
    assert layout.render(month=4, year=21) == tmp_path / "0021/04"
    assert layout.overlaps(other=Layout(tmp_path))
    with pytest.raises(FrozenInstanceError):
        layout.path = tmp_path  # type: ignore[misc]  # Exercise runtime immutability.


def test_copy_and_pickle_preserve_subclass_state(tmp_path: Path) -> None:
    original = TaggedLayout(tmp_path / "{year}", tag="keep")
    assert original.root == tmp_path
    for restored in (copy(original), pickle.loads(pickle.dumps(original))):
        assert restored == original
        assert restored.root == tmp_path


def test_pre_lean_dataclass_pickle_rebuilds_its_native_layout() -> None:
    # Protocol 0 pickle from Layout(Path("archive/{year}")) before the Lean migration.
    legacy = (
        b"ccopy_reg\n_reconstructor\np0\n(cphoto_keeper.layout\nLayout\np1\n"
        b"c__builtin__\nobject\np2\nNtp3\nRp4\n(dp5\nVpath\np6\n"
        b"cpathlib\nPosixPath\np7\n(Varchive\np8\nV{year}\np9\ntp10\n"
        b"Rp11\nsVbase\np12\nNsb."
    )
    restored = pickle.loads(legacy)
    assert restored == Layout(Path("archive/{year}"))
    assert restored.render(7, 1) == Path("archive/0007")


def test_folder_walk_round_trips_filesystem_bytes_and_propagates_scan_errors(
    tmp_path: Path,
) -> None:
    raw = tmp_path / os.fsdecode(b"camera-\xff")
    (raw / "0017").mkdir(parents=True)
    layout = Layout(raw / "{year}")
    assert layout.folders() == [Folder(raw / "0017", 17)]
    with pytest.raises(FileNotFoundError) as exc:
        Layout(tmp_path / "missing/{year}").folders()
    assert Path(exc.value.filename) == tmp_path / "missing"


def test_folder_walk_checks_the_explicit_base_and_parent_components(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not relative to its base"):
        Layout(tmp_path / "source", base=tmp_path / "outside").folders()
    with pytest.raises(ValueError, match="not relative to its base"):
        Layout(tmp_path, base=Path()).folders()
    with pytest.raises(KeeperError, match="escapes"):
        Layout(tmp_path / "../{year}", base=tmp_path).folders()


def test_folder_walk_skips_known_regular_file_in_listable_directory(tmp_path: Path) -> None:
    (tmp_path / "2024").touch()
    tmp_path.chmod(0o400)
    try:
        # Some filesystems report DT_UNKNOWN and require a separate stat even for scandir.
        with os.scandir(tmp_path) as entries:
            try:
                assert not next(entries).is_dir(follow_symlinks=False)
            except PermissionError:
                pytest.skip("directory entry types are unavailable on this filesystem")
        assert Layout(tmp_path / "{year}").folders() == []
    finally:
        tmp_path.chmod(0o700)


def test_entry_type_error_only_propagates_for_a_matching_date(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = Mock()
    entry.is_dir.side_effect = PermissionError(errno.EACCES, os.strerror(errno.EACCES))
    monkeypatch.setattr(os, "scandir", lambda _fd: nullcontext([entry]))
    layout = Layout(tmp_path / "{year}")
    for name in ("unrelated", "2_24", "２０２４", "12345"):
        entry.name = name
        assert layout.folders() == []
    entry.is_dir.assert_not_called()
    entry.name = "13"
    assert Layout(tmp_path / "{month}").folders() == []
    entry.name = "2024"
    with pytest.raises(PermissionError) as error:
        layout.folders()
    assert error.value.filename == str(tmp_path / "2024")


def test_failed_directory_scan_closes_descriptor_and_reports_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    descriptors = []

    def fail(fd: int) -> Never:
        descriptors.append(fd)
        raise OSError(errno.EIO, os.strerror(errno.EIO))

    monkeypatch.setattr(os, "scandir", fail)
    with pytest.raises(OSError, check=lambda exc: exc.errno == errno.EIO) as error:
        Layout(tmp_path / "{year}").folders()
    assert error.value.filename == str(tmp_path)
    with pytest.raises(OSError, check=lambda exc: exc.errno == errno.EBADF):
        os.fstat(descriptors[0])


def test_overlaps_returns_python_booleans_and_render_keeps_large_signed_years() -> None:
    layout = Layout(Path("archive/{year}"))
    assert layout.overlaps(Layout(Path("archive/2024"))) is True
    assert layout.overlaps(Layout(Path("archive/raw"))) is False
    for year in (-(10**50), 10**50):
        assert layout.render(year, 1) == Path("archive") / str(year)


def test_folder_walk_reraises_the_original_callback_exception(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    interrupted = KeyboardInterrupt("cancelled")
    monkeypatch.setattr(os, "scandir", Mock(side_effect=interrupted))
    with pytest.raises(KeyboardInterrupt) as raised:
        Layout(tmp_path / "{year}").folders()
    assert raised.value is interrupted


def test_interrupt_while_entering_python_from_lean(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    def interrupted(*_args: object) -> Never:
        raise KeyboardInterrupt("cancelled")

    monkeypatch.setattr("photo_keeper._layout_fs.query", interrupted)
    with pytest.raises(KeyboardInterrupt, match="cancelled"):
        Layout(tmp_path / "{year}").folders()


@pytest.mark.parametrize(
    ("value", "expected"),
    [([0, 255], True), ([-1], False), ([256], False), ([True], False), ("name", False)],
)
def test__is_octets(*, value: JsonValue, expected: bool) -> None:
    assert Layout._is_octets(value) is expected


def test__folder_error__preserves_errno_and_filename() -> None:
    message = json.dumps({"os": {"number": errno.EACCES, "path": list(b"archive/2024")}})
    error = Layout._folder_error(message)
    assert isinstance(error, PermissionError)
    assert error.errno == errno.EACCES
    assert error.filename == "archive/2024"
