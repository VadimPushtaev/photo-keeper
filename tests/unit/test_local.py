"""Local scanner and route precedence observed through the CLI."""

import os
from pathlib import Path

import pytest

from photo_keeper.cli import main
from tests.local_cli import local_chain


def test_run__folder_year_zero_overrides_mtime_year_only(tmp_path: Path) -> None:
    raw = tmp_path / "input/0000/trip/mountain.HEIC"
    archive = tmp_path / "archive"
    archive.mkdir()
    raw.parent.mkdir(parents=True)
    raw.write_bytes(b"view")
    os.utime(raw, (1748779200, 1748779200))  # June 2025
    config = tmp_path / "config.toml"
    config.write_text(
        '[[chains]]\nname = "local"\nenabled = true\n[[chains.steps]]\ntype = "organize"\n'
        f'from = {{local = "{tmp_path}/input/{{year}}"}}\nto = "{archive}/{{year}}/{{month}}"\n'
        'date_source = "modified"\n'
    )
    assert main(["--config", str(config), "run", "local"]) == 0
    assert (archive / "0000/06/trip/mountain.HEIC").read_bytes() == b"view"


@pytest.mark.parametrize("dry", [True, False])
def test_run__nonrecursive_scan_skips_internal_and_nested_items(
    *, tmp_path: Path, dry: bool
) -> None:
    raw, archive, command = local_chain(tmp_path)
    config = Path(command[1])
    config.write_text(config.read_text() + "recursive = false\n")
    (raw / ".photo-keeper-tmp").touch()
    (raw / "picture").touch()
    (raw / "nested").mkdir()
    (raw / "nested/movie").touch()
    assert main([*command, "--dry-run"] if dry else command) == 0
    assert (archive / "picture").is_file() == (not dry)
    assert not (archive / "nested").exists()
    assert not (archive / ".photo-keeper-tmp").exists()
    assert (raw / "nested/movie").exists()


def test_run__directory_disappearing_does_not_repeat_the_walk(tmp_path: Path) -> None:
    source, archive, command = local_chain(tmp_path)
    source.rmdir()
    assert main(command) == 0
    assert not list(archive.glob("*.jpg"))
