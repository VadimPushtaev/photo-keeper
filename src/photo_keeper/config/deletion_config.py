"""Validated configuration for rclone copy chains."""

from dataclasses import dataclass


@dataclass(frozen=True, kw_only=True)
class DeletionConfig:
    source: bool = False
    raw: bool = False
    archive: bool = False
