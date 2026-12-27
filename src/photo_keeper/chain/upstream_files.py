from __future__ import annotations

from typing import TYPE_CHECKING

from photo_keeper.bindings.library import library
from photo_keeper.bindings.listings import folded_name

if TYPE_CHECKING:
    from pathlib import Path

    from photo_keeper._lean_runtime.library import Presence
    from photo_keeper.storage.local_storage import LocalStorage


class UpstreamFiles:
    def __init__(self, *, entries: Presence, storage: LocalStorage) -> None:
        self.storage = storage
        self.index = entries

    def contains(self, *, path: Path, relative: Path, size: int, checksum: tuple[str, str]) -> bool:
        known = [checksum]
        name = folded_name(relative)
        while True:
            present, kind = library.upstream_match(self.index, name, str(size), known)
            if kind is None:
                return present
            known.append((kind, self.storage.digest(path=path, kind=kind)))
