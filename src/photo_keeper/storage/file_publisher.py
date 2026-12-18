import hashlib
import os
from pathlib import Path

from photo_keeper.errors import KeeperError
from photo_keeper.storage.local_storage import LocalStorage

_MAX_FILENAME_BYTES = 255


class FilePublisher:
    def __init__(self, *, root: Path, storage: LocalStorage) -> None:
        self.root = root
        self.storage = storage

    @staticmethod
    def alternate(*, target: Path, digest: str) -> Path:
        name = f"{target.stem}--{digest}{target.suffix}"
        if len(name.encode()) > _MAX_FILENAME_BYTES:
            # Preserve a normal extension and distinguish long names sharing a prefix.
            suffix = target.suffix.encode()[:32].decode(errors="ignore")
            name_hash = hashlib.sha256(target.name.encode()).hexdigest()[:12]
            ending = f"--{name_hash}--{digest}{suffix}"
            stem = target.stem.encode()[: _MAX_FILENAME_BYTES - len(ending.encode())].decode(
                errors="ignore"
            )
            name = stem + ending
        return target.with_name(name)

    def choose(
        self,
        *,
        target: Path,
        size: int,
        checksum: tuple[str, str],
    ) -> tuple[Path, bool]:
        kind, digest = checksum
        alternate = self.alternate(target=target, digest=digest)
        self.storage.check_path(root=self.root, path=target)
        original_size = self.storage.size(target)
        if original_size == size and self.storage.digest(path=target, kind=kind) == digest:
            return target, True
        # Check the alternate too, since the original could have been moved out of the archive.
        self.storage.check_path(root=self.root, path=alternate)
        alternate_size = self.storage.size(alternate)
        if alternate_size == size and self.storage.digest(path=alternate, kind=kind) == digest:
            return alternate, True
        if original_size is None:
            return target, False
        if alternate_size is not None:
            raise KeeperError(f"Conflicting content already exists at {alternate}")
        return alternate, False

    def publish(
        self,
        *,
        preferred: Path,
        staged: Path,
        size: int,
        checksum: tuple[str, str],
    ) -> tuple[Path, bool]:
        """Publish atomically and recheck either filename if another publisher won the race."""
        # A concurrent run can claim the preferred name and then the checksum-suffixed name.
        for _ in range(3):
            target, unchanged = self.choose(target=preferred, size=size, checksum=checksum)
            if unchanged:
                return target, True
            try:
                os.link(staged, target)
            except FileExistsError:
                continue
            return target, False
        raise KeeperError(f"Destination kept changing while publishing: {preferred}")
