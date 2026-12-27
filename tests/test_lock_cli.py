"""Cross-release lock compatibility, exercised through the installed command."""

import fcntl
import json
import os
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
    cli: list[str | Path] = [
        Path(sys.executable).with_name("photo-keeper"),
        "--config",
        config,
        "run",
        "camera",
    ]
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
    args: list[str | Path] = [
        Path(sys.executable).with_name("photo-keeper"),
        "--config",
        config,
        "run",
        "camera",
    ]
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


@pytest.mark.parametrize(
    ("active_path", "mode", "dry", "allowed"),
    [
        ("other", "delete", False, True),
        ("out", "publish", False, True),
        ("in", "read", False, True),
        ("out/child", "delete", False, False),
        ("in", "publish", False, False),
        ("out", True, True, True),
        ("in", False, False, True),
    ],
)
def test_run__access_compatibility(
    *, tmp_path: Path, active_path: str, mode: str | bool, dry: bool, allowed: bool
) -> None:
    source, archive = tmp_path / "in", tmp_path / "out"
    source.mkdir()
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="camera"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{source}"}}\nto="{archive}"\n'
    )
    registry = tmp_path / ".local/state/photo-keeper/locks"
    registry.mkdir(parents=True)
    record = registry / ".photo-keeper-run-older"
    with record.open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        json.dump(["older", [[str(tmp_path / active_path), mode]]], handle)
        handle.flush()
        args: list[str | Path] = [
            Path(sys.executable).with_name("photo-keeper"),
            "--config",
            config,
            "run",
            "camera",
        ]
        if dry:
            args.append("--dry-run")
        result = subprocess.run(args, capture_output=True, text=True, check=False)  # noqa: S603
    assert result.returncode == (0 if allowed else 1)
    if not allowed:
        assert "overlapping path" in result.stderr


@pytest.mark.parametrize(
    "record",
    [
        "{",
        "{}",
        "[1, []]",
        '["phone", [123]]',
        *[f'["phone", [["/in", {token}]]]' for token in ('"unknown"', '"true"', "1", "null")],
    ],
)
def test_run__malformed_live_record_blocks_writes(tmp_path: Path, record: str) -> None:
    source, archive = tmp_path / "in", tmp_path / "out"
    source.mkdir()
    archive.mkdir()
    (source / "photo.jpg").write_bytes(b"pending")
    config = tmp_path / "config.toml"
    config.write_text(
        '[[chains]]\nname="camera"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
        f'from={{local="{source}"}}\nto="{archive}"\n'
    )
    registry = tmp_path / ".local/state/photo-keeper/locks"
    registry.mkdir(parents=True)
    with (registry / ".photo-keeper-run-live").open("w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        handle.write(record)
        handle.flush()
        cli: list[str | Path] = [
            Path(sys.executable).with_name("photo-keeper"),
            "--config",
            config,
            "run",
            "camera",
        ]
        result = subprocess.run(cli, capture_output=True, text=True, check=False)  # noqa: S603
    assert result.returncode == 1
    assert "active lock record" in result.stderr
    assert not (archive / "photo.jpg").exists()


def test_run__active_record_covers_previous_outputs_and_retains_filename_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = tmp_path / os.fsdecode(b"camera-\xff")
    for folder in ("raw", "album", "saved"):
        (home / folder).mkdir(parents=True)
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname="trip"\nenabled=true\n'
        '[[chains.steps]]\ntype="copy"\nfrom={rclone="fixture:camera"}\nto="~/raw"\n'
        '[[chains.steps]]\ntype="organize"\nfrom="previous"\nto="~/album"\n'
        'routes={png="screens"}\n'
        '[[chains.steps]]\ntype="copy"\nfrom="previous"\nto="~/saved"\ndelete_source=true\n'
    )
    registry = home / ".local/state/photo-keeper/locks"
    snapshot = tmp_path / "lock.json"
    executable = tmp_path / "rclone"
    executable.write_text(
        f"#!{sys.executable}\nfrom pathlib import Path\n"
        'records=Path.home().joinpath(".local/state/photo-keeper/locks")\n'
        f"Path({str(snapshot)!r}).write_bytes(next(records.glob('.photo-keeper-run-*')).read_bytes())\n"
        "print('[]')\n"
    )
    executable.chmod(0o700)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    cli: list[str | Path] = [
        Path(sys.executable).with_name("photo-keeper"),
        "--config",
        config,
        "run",
        "trip",
    ]
    subprocess.run(cli, check=True)  # noqa: S603
    name, access = json.loads(snapshot.read_text())
    assert name == "trip"
    assert access == [
        [str(home / "raw"), "publish"],
        ["fixture:/camera", "read"],
        [str(home / "album"), "publish"],
        [str(home / "album/screens"), "publish"],
        [str(home / "raw"), "read"],
        [str(home / "saved"), "publish"],
        [str(home / "album"), "delete"],
        [str(home / "album/screens"), "delete"],
    ]
    assert list(registry.glob(".photo-keeper-run-*")) == []
