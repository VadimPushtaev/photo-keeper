from pathlib import Path

import pytest

from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.locking.run_locks import RunLocks
from photo_keeper.media.media_reader import MediaReader

from .fake_rclone import FakeRclone


@pytest.fixture(autouse=True)
def isolate_chain_locks(monkeypatch, tmp_path):
    monkeypatch.setattr(
        RunLocks, "for_user", classmethod(lambda cls: cls(directory=tmp_path / "locks"))
    )


@pytest.fixture
def remote():
    return FakeRclone()


@pytest.fixture
def chain(tmp_path: Path, monkeypatch) -> ChainConfig:
    root = tmp_path / "photos"
    root.mkdir()
    monkeypatch.setattr(MediaReader, "capture_year", lambda path: None)
    return ChainConfig(
        name="test-copy",
        enabled=True,
        source="cloud:Camera Uploads",
        destination=root,
        subdirectory="phone/__raw__",
    )
