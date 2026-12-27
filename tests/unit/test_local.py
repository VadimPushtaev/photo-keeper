"""Local scanner and route precedence observed through the CLI."""

import errno
import os
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from photo_keeper.cli import main
from tests.local_cli import local_chain, organize_command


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


def test_run__file_moved_before_its_turn_in_a_directory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    raw, _, command = organize_command(tmp_path)
    photos = {raw / "one.jpg", raw / "two.jpg"}
    for photo in photos:
        photo.write_bytes(b"keep")

    def read_metadata(argv: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        next(iter(photos - {Path(argv[-1])})).rename(tmp_path / "moved.jpg")
        return subprocess.CompletedProcess(argv, 0, "[{}]")

    monkeypatch.setattr(subprocess, "run", read_metadata)
    assert main([*command, "--dry-run"]) == 0
    assert "sort_planned=1" in capsys.readouterr().out
    assert (tmp_path / "moved.jpg").read_bytes() == b"keep"


def test_run__rechecks_a_file_when_directory_entry_type_is_unknown(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, archive, command = local_chain(tmp_path)
    (raw / "pic.jpg").write_bytes(b"photo")
    (raw / ".photo-keeper-tmp").write_bytes(b"internal")
    scan = os.scandir

    def flaky_scan(path: str | int) -> MagicMock:
        with scan(path) as iterator:
            rows: list[os.DirEntry[str]] = []
            for entry in iterator:
                if entry.name in {"pic.jpg", ".photo-keeper-tmp"}:
                    proxy = Mock(wraps=entry)
                    proxy.name = entry.name
                    proxy.is_dir.side_effect = PermissionError(errno.EACCES, "cannot inspect entry")
                    rows.append(proxy)
                else:
                    rows.append(entry)
        listing = MagicMock()
        listing.__enter__.return_value = listing
        listing.__iter__.return_value = iter(rows)
        return listing

    monkeypatch.setattr(os, "scandir", flaky_scan)
    assert main(command) == 0
    assert (archive / "pic.jpg").read_bytes() == b"photo"
    assert (raw / ".photo-keeper-tmp").read_bytes() == b"internal"
    assert not (archive / ".photo-keeper-tmp").exists()
