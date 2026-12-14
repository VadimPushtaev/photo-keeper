"""Run local copy and organize steps, and verify their inputs before cleanup."""

from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.local_storage import LocalStorage


class UpstreamFiles:
    """A fresh listing of earlier inputs, including uncertain matches."""

    def __init__(self, *, entries: Sequence[RemoteFile], storage: LocalStorage):
        self.storage = storage
        self.names = {entry.path.as_posix().casefold() for entry in entries}
        self.by_size: dict[int, list[RemoteFile]] = defaultdict(list)
        for entry in entries:
            self.by_size[entry.size].append(entry)

    def contains(self, *, path: Path, relative: Path, size: int, checksum: tuple[str, str]) -> bool:
        if relative.as_posix().casefold() in self.names or self.by_size[-1]:
            return True
        original_kind, original_digest = checksum
        hashes = {original_kind: original_digest}
        for entry in self.by_size[size]:
            if entry.checksum is None:
                return True
            kind, expected = entry.checksum
            if kind not in hashes:
                hashes[kind] = self.storage.digest(path=path, kind=kind)
            if hashes[kind] == expected:
                return True
        return False
