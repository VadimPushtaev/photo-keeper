from collections.abc import Sequence
from pathlib import Path

from photo_keeper.bindings.library import library
from photo_keeper.bindings.listings import folded_name, listing_row, snapshot
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.local_storage import LocalStorage


class UpstreamFiles:
    def __init__(self, *, entries: Sequence[RemoteFile], storage: LocalStorage) -> None:
        self.storage = storage
        self.index = library.upstream_index(
            [
                snapshot(
                    listing_row(path=e.path, size=e.size, modified=None, checksum=e.checksum)
                    for e in entries
                )
            ]
        )

    def contains(self, *, path: Path, relative: Path, size: int, checksum: tuple[str, str]) -> bool:
        known = [checksum]
        name = folded_name(relative)
        while True:
            present, kind = library.upstream_match(self.index, name, str(size), known)
            if kind is None:
                return present
            known.append((kind, self.storage.digest(path=path, kind=kind)))
