"""Run local copy and organize steps, and verify their inputs before cleanup."""

from dataclasses import dataclass
from pathlib import Path

from photo_keeper.layout import Folder, Layout


@dataclass(frozen=True, kw_only=True)
class LocalFile:
    layout: Layout
    folder: Folder
    path: Path

    @property
    def relative(self) -> Path:
        return self.path.relative_to(self.folder.path)
