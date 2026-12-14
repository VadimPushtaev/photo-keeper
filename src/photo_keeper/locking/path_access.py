from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from photo_keeper.layout import Layout

type AccessMode = Literal["read", "publish", "delete"]


@dataclass(frozen=True, kw_only=True)
class PathAccess:
    path: Path  # An absolute local path or a relative rclone remote and folder.
    mode: AccessMode

    def conflicts(self, other: "PathAccess") -> bool:
        if self.mode == other.mode and self.mode != "delete":
            return False
        if self.path.is_absolute() != other.path.is_absolute():
            return False
        if self.path.is_absolute():
            return Layout(self.path).overlaps(Layout(other.path))
        left = Path(str(self.path).casefold())
        right = Path(str(other.path).casefold())
        return left.is_relative_to(right) or right.is_relative_to(left)
