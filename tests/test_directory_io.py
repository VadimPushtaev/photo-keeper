import json
import os
from pathlib import Path

import pytest

from photo_keeper._directory_io import scandir


def test_scandir__retains_raw_names_and_never_follows_symlinks(tmp_path: Path) -> None:
    name = os.fsdecode(b"photo-\xff")
    (tmp_path / name).touch()
    (tmp_path / "sub").mkdir()
    link = tmp_path / "link"
    link.symlink_to(tmp_path / "sub")
    result = {
        bytes.fromhex(key).decode("utf-8", "surrogatepass"): (kind, errno)
        for key, (kind, errno) in json.loads(scandir(os.fsencode(tmp_path)))
    }
    assert result == {name: ("file", 0), "sub": ("directory", 0), "link": ("other", 0)}
    with pytest.raises(NotADirectoryError):
        scandir(os.fsencode(link))


def test_scandir__filters_unrelated_archive_entries_before_serialization(tmp_path: Path) -> None:
    for name in ("notes", "2024", "23", "2025"):
        (tmp_path / name).mkdir()
    rows = json.loads(scandir(os.fsencode(tmp_path), "[0-9]{4}"))
    assert {bytes.fromhex(hex_name) for hex_name, _ in rows} == {b"2024", b"2025"}
