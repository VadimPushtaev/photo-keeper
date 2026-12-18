from pathlib import Path

import pytest

from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.media.media_reader import MediaReader

from .fake_rclone import FakeRclone


@pytest.fixture(autouse=True)
def isolate_chain_locks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))


@pytest.fixture
def remote() -> FakeRclone:
    return FakeRclone()


@pytest.fixture
def chain(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ChainConfig:
    root = tmp_path / "photos"
    root.mkdir()
    monkeypatch.setattr(MediaReader, "capture_year", lambda _path: None)
    return ChainConfig(
        name="test-copy",
        enabled=True,
        source="cloud:Camera Uploads",
        destination=root,
        subdirectory="phone/__raw__",
    )
