import errno
import json
import os
import stat
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper._directory_io import lstat_mode, scandir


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


def test_scandir__reports_an_entry_error_for_lean_to_classify(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = Mock()
    entry.name = "2024"
    entry.is_dir.side_effect = PermissionError(errno.EACCES, "cannot inspect")
    monkeypatch.setattr(os, "scandir", Mock(return_value=nullcontext([entry])))
    assert json.loads(scandir(os.fsencode(tmp_path))) == [[b"2024".hex(), ["other", errno.EACCES]]]


def test_scandir__preserves_directory_name_and_errno_on_read_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(os, "scandir", Mock(side_effect=PermissionError(errno.EACCES, "denied")))
    with pytest.raises(PermissionError) as error:
        scandir(os.fsencode(tmp_path))
    assert error.value.filename == str(tmp_path)
    assert error.value.errno == errno.EACCES


def test_scandir__propagates_host_failure_without_errno(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    entry = Mock()
    entry.name = "2024"
    error = OSError("filesystem failed")
    entry.is_dir.side_effect = error
    monkeypatch.setattr(os, "scandir", Mock(return_value=nullcontext([entry])))
    with pytest.raises(OSError, match="filesystem failed") as raised:
        scandir(os.fsencode(tmp_path))
    assert raised.value is error


def test_lstat_mode__distinguishes_a_missing_path_from_a_dangling_symlink(tmp_path: Path) -> None:
    target, link = tmp_path / "absent", tmp_path / "link"
    link.symlink_to(target)
    assert lstat_mode(str(target)) == 0
    assert lstat_mode("a\x00b") == 0
    assert stat.S_ISLNK(lstat_mode(str(link)))
    assert stat.S_ISDIR(lstat_mode(str(tmp_path)))
