"""Validated configuration for rclone copy chains."""

from dataclasses import dataclass
from pathlib import Path

from photo_keeper.config.chain_config import ChainConfig


@dataclass(frozen=True, kw_only=True)
class AppConfig:
    chains: tuple[ChainConfig, ...] = ()
    rclone_config: Path | None = None
