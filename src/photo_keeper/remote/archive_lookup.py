"""Run ordered copy and organize steps and verify their cleanup conditions."""

import os
from pathlib import Path

from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.storage.local_storage import LocalStorage


class ArchiveLookup:
    """Cache each relevant archive directory's names for the planning pass."""

    def __init__(self, layout: Layout):
        self.root = layout.root
        self.folders = layout.folders()
        self._names: dict[Path, set[str]] = {}

    def contains(self, path: Path) -> bool:
        parent = path.parent
        if parent not in self._names:
            try:
                LocalStorage.check_path(root=self.root, path=parent)
                with os.scandir(parent) as entries:
                    names = {entry.name.casefold() for entry in entries}
            except (KeeperError, FileNotFoundError, NotADirectoryError):
                names = set()
            self._names[parent] = names
        # The final stat and hash use the actual path, so this also works on NTFS.
        return path.name.casefold() in self._names[parent]
