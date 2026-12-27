"""Layout behavior visible from the installed application."""

import errno
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from photo_keeper.cli import main


def test_run__discovers_only_real_matching_directories(tmp_path: Path) -> None:
    base = tmp_path.joinpath(*(["x"] * 97))
    out = tmp_path / "out"
    for year in ("0001", "2024", "2_24", "２０２４"):
        directory = base / year / "07"
        directory.mkdir(parents=True)
        (directory / "image").write_bytes(year.encode())
    (base / "0017").symlink_to(base / "0001", target_is_directory=True)
    (base / "2025").touch()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="trip"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{base}/{{year}}/{{month}}"}}\nto="{out}/{{year}}/{{month}}"\n'
        'date_source="modified"\n'
    )
    out.mkdir()
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(main, ["--config", str(config), "run", "trip"]).result() == 0
    assert {p.relative_to(out) for p in out.rglob("image")} == {
        Path("0001/07/image"),
        Path("2024/07/image"),
    }


def test_run__rescans_folders_and_keeps_filename_bytes(tmp_path: Path) -> None:
    raw, out = tmp_path / "raw", tmp_path / "out"
    raw.mkdir()
    out.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="camera"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{raw}/{{year}}"}}\nto="{out}/{{year}}"\ndate_source="modified"\n'
    )
    args = ["--config", str(config), "run", "camera"]
    name = os.fsdecode(b"camera-\xff")
    for year in ("2024", "2025"):
        folder = raw / year
        folder.mkdir()
        (folder / name).mkdir()
        (folder / name / "image").write_bytes(year.encode())
        assert main(args) == 0
        assert (out / year / name / "image").read_bytes() == year.encode()
    assert (out / "2024" / name / "image").read_bytes() == b"2024"


def test_run__refuses_destination_symlink_before_traversal(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    link = tmp_path / "alias"
    link.symlink_to(tmp_path, target_is_directory=True)
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="camera"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{raw}"}}\nto="{link}/{{year}}/album"\n'
    )
    assert main(["--config", str(config), "run", "camera"]) == 1
    assert "symlink" in caplog.text


def test_run__permission_error_in_source_is_not_an_empty_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    source, archive = tmp_path / "input [Errno 40]", tmp_path / "archive"
    source.mkdir()
    archive.mkdir()
    photo = source / "photo.jpg"
    photo.write_bytes(b"keep")
    config = tmp_path / "config.toml"
    config.write_text(
        '[[chains]]\nname="trip"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{source}"}}\nto="{archive}"\ndate_source="modified"\n'
    )
    lstat = os.lstat

    def deny_source(path: str | Path, *, dir_fd: int | None = None) -> os.stat_result:
        if Path(path) == source:
            raise PermissionError(errno.EACCES, "denied", str(source))
        return lstat(path, dir_fd=dir_fd)

    monkeypatch.setattr(os, "lstat", deny_source)
    assert main(["--config", str(config), "run", "trip"]) == 1
    assert "denied" in caplog.text
    assert photo.read_bytes() == b"keep"


def test_run__unencodable_basename_stops_the_chain_before_cleanup(tmp_path: Path) -> None:
    raw, archive = tmp_path / "input", tmp_path / "out"
    raw.mkdir()
    archive.mkdir()
    photo = raw / os.fsdecode(b"camera-\xff")
    photo.write_bytes(b"keep")
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="trip"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{raw}"}}\nto="{archive}"\ndate_source="modified"\ndelete_source=true\n'
    )
    command = [sys.executable, "-m", "photo_keeper", "--config", str(config), "run", "trip"]
    result = subprocess.run(command, capture_output=True, check=False)  # noqa: S603
    assert result.returncode == 1
    assert b"UnicodeEncodeError" in result.stderr
    assert photo.read_bytes() == b"keep"
    assert not (archive / photo.name).exists()
