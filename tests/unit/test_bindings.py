import json
import os
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper import _layout_fs
from photo_keeper.bindings import conversions
from photo_keeper.bindings.library import library


def test__file_kind__distinguishes_directory_and_dangling_symlink(tmp_path: Path) -> None:
    link = tmp_path / "link"
    missing = tmp_path / "missing"
    link.symlink_to(missing)
    assert _layout_fs._file_kind(str(tmp_path)) == "directory"
    assert _layout_fs._file_kind(str(link)) == "symlink"
    assert _layout_fs._file_kind(str(missing)) == "other"


def test__directory_entries__filters_names_and_excludes_symlinks(tmp_path: Path) -> None:
    for name in ("2024", "24", "2024-extra"):
        (tmp_path / name).mkdir()
    (tmp_path / "2025").touch()
    (tmp_path / "2026").symlink_to(tmp_path / "2024", target_is_directory=True)
    rows = _layout_fs._directory_entries(path=str(tmp_path), pattern=r"\d{4}")
    assert json.loads(rows) == [["2024", None]]


def test_query__returns_original_filesystem_error(tmp_path: Path) -> None:
    missing = tmp_path / "missing"
    error = _layout_fs.query(os.fsencode(missing), ".*")
    assert isinstance(error, FileNotFoundError)
    assert error.filename == str(missing)


def test_encode__preserves_surrogates() -> None:
    assert conversions.encode("x\udcff") == b"x\xed\xb3\xbf"


@pytest.mark.parametrize("octets", [b"x\xed\xb3\xbf", [120, 237, 179, 191]])
def test_path__preserves_surrogates(octets: bytes | list[int]) -> None:
    assert conversions.path(octets) == Path("x\udcff")


def test_decimal__preserves_large_integer() -> None:
    assert conversions.decimal(-(10**30)) == "-1" + "0" * 30


def test_folder_path(monkeypatch: pytest.MonkeyPatch) -> None:
    lean_value = object()
    path_bytes = Mock(return_value=b"archive/2025")
    monkeypatch.setattr(library, "path_bytes", path_bytes)
    assert conversions.folder_path(lean_value) == Path("archive/2025")
    path_bytes.assert_called_once_with(lean_value)


def test_layout_args__retains_original_and_casefolded_components() -> None:
    components = [(b"Stra\xc3\x9fe", b"strasse"), (b"{year}", b"{year}")]
    template = Path("Straße/{year}")
    assert conversions.layout_args(template) == (components, None)
    assert conversions.layout_args(template, base=Path("Straße")) == (
        components,
        [b"Stra\xc3\x9fe"],
    )
