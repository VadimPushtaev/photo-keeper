import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.config_command import command, listed
from tests.remote_command import remote_config
from tests.scripted_rclone import ScriptedRclone


def test_run__orphaned_writer_keeps_lock_after_parent_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config, root = remote_config(tmp_path, template="{year}")
    remote = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    remote.listing([listed("photo.jpg", "image", "2026-01-01T10:00:00Z")])
    remote.queue("copy", writes={"photo.jpg": "partial"}, pause=True)
    cli = Path(sys.executable).with_name("photo-keeper")
    with subprocess.Popen([cli, "--config", config, "run", "camera"]) as parent:  # noqa: S603
        try:
            for _ in range(200):
                if (remote.directory / "ready").exists():
                    break
                time.sleep(0.05)
            assert (remote.directory / "ready").exists()
            parent.kill()
            parent.wait(timeout=5)
            (stage,) = root.glob(".photo-keeper-stage-*")
            record = tmp_path / ".local/state/photo-keeper/locks" / stage.name
            os.utime(record, (1, 1))
            remote.listing([])
            command(config, "run", "camera")
            assert (stage / "photo.jpg").read_text() == "partial"
        finally:
            (remote.directory / "resume").touch()
            if parent.poll() is None:
                parent.kill()

    with record.open() as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
    remote.listing([])
    command(config, "run", "camera", "--dry-run")
    assert stage.exists()
    remote.listing([])
    command(config, "run", "camera")
    assert not stage.exists()
    assert not record.exists()


def test_run__preserves_unverified_or_recent_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config, root = remote_config(tmp_path, template="{year}")
    remote = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    registry = tmp_path / ".local/state/photo-keeper/locks"
    registry.mkdir(parents=True)
    for name in ("recent", "unregistered", "replaced", "symlink", "invalid", "elsewhere"):
        stage = root / f".photo-keeper-stage-{name}"
        stage.mkdir()
        record = registry / stage.name
        if name == "unregistered":
            continue
        path = tmp_path / stage.name if name == "elsewhere" else stage
        record.write_text(f"{str(path).encode().hex()} {stage.stat().st_ino}")
        if name == "invalid":
            record.write_text("")
        if name in {"replaced", "symlink"}:
            previous = stage.rename(tmp_path / name)
            if name == "symlink":
                stage.symlink_to(previous)
            else:
                stage.mkdir()
        if name != "recent":
            os.utime(record, (1, 1))
    remote.listing([])
    command(config, "run", "camera")
    assert len(list(root.glob(".photo-keeper-stage-*"))) == 6
