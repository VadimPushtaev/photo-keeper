"""List, copy, and delete files through named rclone remotes."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True, kw_only=True)
class RemoteFile:
    path: Path
    size: int
    modified: datetime | None
    checksum: tuple[str, str] | None
