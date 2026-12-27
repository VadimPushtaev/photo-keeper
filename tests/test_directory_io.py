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
