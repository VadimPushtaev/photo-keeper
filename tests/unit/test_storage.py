"""Filesystem acceptance checks shared by local and remote publication."""

import hashlib
import os
from pathlib import Path

import pytest

from photo_keeper.cli import main
from tests.local_cli import local_chain


def test_run__keeps_long_unicode_alternates_distinct(tmp_path: Path) -> None:
    raw, archive, command = local_chain(tmp_path)
    stem = "猫" * 80
    for end in ("x", "y"):
        name = f"{stem}{end}.jpg"
        (raw / name).write_bytes(b"new")
        (archive / name).write_bytes(b"old")
    assert main(command) == 0
    digest = hashlib.sha256(b"new").hexdigest()
    alternates = list(archive.glob(f"*--{digest}.jpg"))
    assert len(alternates) == 2  # Both input names share all the retained prefix bytes.
    assert all(len(os.fsencode(path.name)) <= 255 for path in alternates)
    assert all(path.read_bytes() == b"new" for path in alternates)
    assert not list(raw.iterdir())


@pytest.mark.parametrize("kind", ["directory", "broken-link", "different-alternate"])
def test_run__refuses_unsafe_or_occupied_archive_names(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], kind: str
) -> None:
    raw, archive, command = local_chain(tmp_path)
    source = raw / "sub/photo"
    source.parent.mkdir()
    source.write_bytes(b"photo")
    target = archive / "sub/photo"
    digest = hashlib.sha256(b"photo").hexdigest()
    if kind == "broken-link":
        target.parent.symlink_to(tmp_path / "missing", target_is_directory=True)
    else:
        target.parent.mkdir()
        if kind == "directory":
            target.mkdir()
        else:
            target.write_bytes(b"first")
            target.with_name(f"photo--{digest}").write_bytes(b"other")
    assert main(command) == 1
    assert "failed=1" in capfd.readouterr().out
    assert source.read_bytes() == b"photo"
    if kind == "different-alternate":
        assert target.read_bytes() == b"first"
        assert target.with_name(f"photo--{digest}").read_bytes() == b"other"


def test_run__publishes_empty_files_and_verifies_equal_sizes(tmp_path: Path) -> None:
    raw, archive, command = local_chain(tmp_path)
    (raw / "new").touch()
    (archive / "same").touch()
    (raw / "same").touch()
    (raw / "changed").write_bytes(b"new")
    (archive / "changed").write_bytes(b"old")
    assert main(command) == 0
    assert (archive / "new").read_bytes() == b""
    assert (archive / "same").read_bytes() == b""
    (alternate,) = archive.glob("changed--*")
    assert (archive / "changed").read_bytes() == b"old"
    assert alternate.read_bytes() == b"new"
    assert not list(raw.iterdir())


@pytest.mark.parametrize("filename", ["photo.", "..jpg", ".hidden", "a.b.jpg"])
def test_run__reuses_alternate_with_the_host_pathlib_suffix(
    tmp_path: Path, filename: str, capsys: pytest.CaptureFixture[str]
) -> None:
    raw, archive, command = local_chain(tmp_path)
    source, preferred = raw / filename, archive / filename
    source.write_bytes(b"new")
    preferred.write_bytes(b"old")
    digest = hashlib.sha256(b"new").hexdigest()
    existing = preferred.with_name(f"{preferred.stem}--{digest}{preferred.suffix}")
    existing.write_bytes(b"new")
    assert main(command) == 0
    assert "unchanged=1" in capsys.readouterr().out
    assert preferred.read_bytes() == b"old"
    assert existing.read_bytes() == b"new"
    assert not source.exists()
