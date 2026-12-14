from pathlib import Path
from typing import override

from photo_keeper.remote.rclone import Rclone
from photo_keeper.storage.local_storage import LocalStorage


class RemoteChecksumStorage(LocalStorage):
    """Verify local files using the checksum reported by a remote provider."""

    def __init__(self, *, client: Rclone) -> None:
        self.client = client

    @override
    def digest(self, *, path: Path, kind: str) -> str:
        if kind in {"quickxor", "mailru"}:
            return self.client.hashsum(kind=kind, path=path)
        return super().digest(path=path, kind=kind)
