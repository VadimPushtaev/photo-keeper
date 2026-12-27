"""Cross-release lock compatibility, exercised through the installed command."""

import fcntl
import json
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("active", "diagnostic"),
    [("camera", "already running"), ("older", "overlapping path")],
)
def test_run__coordinates_with_legacy_lock_holder(
    tmp_path: Path, active: str, diagnostic: str
) -> None:
    source, archive = tmp_path / "source", tmp_path / "archive"
    source.mkdir()
    archive.mkdir()
    (source / "photo.jpg").write_bytes(b"first")
    config = tmp_path / "config.toml"
    config.write_text(
        '[[chains]]\nname="camera"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{source}"}}\nto="{archive}"\ndate_source="modified"\n'
    )
    registry = tmp_path / ".local/state/photo-keeper/locks"
    registry.mkdir(parents=True)
    record = registry / ".photo-keeper-run-old"
    cli = [Path(sys.executable).with_name("photo-keeper"), "--config", config, "run", "camera"]
    with record.open("w") as locked:
        fcntl.flock(locked, fcntl.LOCK_EX)
        json.dump([active, [[str(archive), True]]], locked)
        locked.flush()
        blocked = subprocess.run(cli, capture_output=True, text=True, check=False)  # noqa: S603
        assert blocked.returncode == 1
        assert diagnostic in blocked.stderr
        assert not (archive / "photo.jpg").exists()
        assert record.exists()
    result = subprocess.run(cli, capture_output=True, text=True, check=True)  # noqa: S603
    assert "copied=1" in result.stdout
    assert (archive / "photo.jpg").read_bytes() == b"first"
    assert list(registry.glob(".photo-keeper-run-*")) == []


def test_run__exclusive_destination_lock_and_no_follow(tmp_path: Path) -> None:
    source, archive = tmp_path / "in", tmp_path / "out"
    source.mkdir()
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="camera"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{source}"}}\nto="{archive}"\n'
    )
    args = [Path(sys.executable).with_name("photo-keeper"), "--config", config, "run", "camera"]
    lock = tmp_path / ".photo-keeper.lock"
    with lock.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        result = subprocess.run(args, capture_output=True, text=True, check=False)  # noqa: S603
        assert result.returncode == 1
        assert "Another copy run" in result.stderr
    lock.unlink()
    victim = tmp_path / "unrelated"
    victim.write_bytes(b"leave intact")
    lock.symlink_to(victim)
    result = subprocess.run(args, capture_output=True, text=True, check=False)  # noqa: S603
    assert result.returncode == 1
    assert victim.read_bytes() == b"leave intact"
