import os
from datetime import UTC, datetime
from pathlib import Path

from photo_keeper.bindings.conversions import path as decode_path
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.media.media_reader import MediaReader
from photo_keeper.remote.archive_lookup import ArchiveLookup
from photo_keeper.remote.rclone import Rclone
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage
from photo_keeper.storage.remote_checksum_storage import RemoteChecksumStorage


class ArchiveIO:
    path = staticmethod(decode_path)
    size = staticmethod(LocalStorage.size)

    def __init__(self, *, client: Rclone, step: StepConfig) -> None:
        self.root = step.destination.root
        self.storage = RemoteChecksumStorage(client=client)
        self.publisher = FilePublisher(root=self.root, storage=self.storage)
        self.lookup = ArchiveLookup(step.destination)
        self.directories = self.lookup.directories

    @staticmethod
    def child(directory: Path, relative: bytes, /) -> Path:
        return directory / decode_path(relative)

    @staticmethod
    def capture(file: Path, month: bool, /) -> tuple[int, int] | None:  # noqa: FBT001
        if month:
            captured = MediaReader.read(file).capture_date
            return None if captured is None else (captured.year, captured.month)
        year = MediaReader.capture_year(file)
        return None if year is None else (year, 1)

    def alternate(self, target: Path, digest: str, /) -> Path:
        return self.publisher.alternate(target=target, digest=digest)

    def candidate_size(self, path: Path) -> int | None:
        if not self.lookup.contains(path):
            return None
        try:
            LocalStorage.check_path(root=self.root, path=path)
            return LocalStorage.size(path)
        except (KeeperError, NotADirectoryError):
            return None

    def digest(self, path: Path, kind: str, /) -> str:
        return self.storage.digest(path=path, kind=kind)

    def choose(self, target: Path, size: str, kind: str, digest: str, /) -> tuple[Path, bool]:
        return self.publisher.choose(target=target, size=int(size), checksum=(kind, digest))

    def publish(  # noqa: PLR0913, PLR0917
        self,
        preferred: Path,
        target: Path,
        staged: Path,
        size: str,
        kind: str,
        digest: str,
        stamp: str | None,
        /,
    ) -> tuple[Path, bool]:
        target.parent.mkdir(parents=True, exist_ok=True)
        LocalStorage.check_path(root=self.root, path=target)
        if stamp is not None:
            modified = datetime.fromisoformat(stamp)
            if modified.tzinfo is None:
                modified = modified.replace(tzinfo=UTC)
            os.utime(staged, (modified.timestamp(), modified.timestamp()))
        with staged.open("rb") as file:
            os.fsync(file.fileno())
        return self.publisher.publish(
            preferred=preferred, staged=staged, size=int(size), checksum=(kind, digest)
        )
