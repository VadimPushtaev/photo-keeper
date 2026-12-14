"""Run ordered copy and organize steps and verify their cleanup conditions."""

import os
from datetime import UTC
from pathlib import Path

from photo_keeper.config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.media.media_reader import MediaReader
from photo_keeper.remote.archive_lookup import ArchiveLookup
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage
from photo_keeper.storage.remote_checksum_storage import RemoteChecksumStorage


class RemoteArchive:
    def __init__(self, *, client: Rclone, step: StepConfig) -> None:
        self.step = step
        self.root = step.destination.root
        self.storage = RemoteChecksumStorage(client=client)
        self.publisher = FilePublisher(root=self.root, storage=self.storage)
        self.lookup = ArchiveLookup(step.destination)

    def target(self, *, entry: RemoteFile, path: Path) -> Path:
        output = self.step.destination
        if not output.fields:
            return output.path / entry.path
        year = month = None
        if self.step.date_source == "capture":
            if "{month}" in output.fields:
                captured = MediaReader.read(path).capture_date
                if captured is not None:
                    year, month = captured.year, captured.month
            else:
                year = MediaReader.capture_year(path)
        if year is None:
            if entry.modified is None:
                raise KeeperError(f"No usable date for {entry.path}.")
            year, month = entry.modified.year, entry.modified.month
        return output.render(year, month or 1) / entry.path

    def find_existing(self, entry: RemoteFile) -> Path | None:
        if entry.checksum is None or entry.size < 0:
            return None
        if self.step.date_source == "modified" or not self.step.destination.fields:
            target = self.target(entry=entry, path=self.root)
            target, unchanged = self.publisher.choose(
                target=target, size=entry.size, checksum=entry.checksum
            )
            return target if unchanged else None

        kind, digest = entry.checksum
        for folder in self.lookup.folders:
            target = folder.path / entry.path
            for candidate in (target, self.publisher.alternate(target=target, digest=digest)):
                if not self.lookup.contains(candidate):
                    continue
                # Unrelated years can have an unrelated directory or symlink at this name.
                try:
                    LocalStorage.check_path(root=self.root, path=candidate)
                    size = LocalStorage.size(candidate)
                except (KeeperError, NotADirectoryError):
                    continue
                if size == entry.size and self.storage.digest(path=candidate, kind=kind) == digest:
                    if self.target(entry=entry, path=candidate) == target:
                        return candidate
        return None

    def publish(self, *, entry: RemoteFile, staged: Path) -> tuple[Path, bool, int]:
        size = LocalStorage.size(staged)
        if size is None:
            raise KeeperError("rclone did not download the listed file.")
        if entry.size >= 0 and size != entry.size:
            raise KeeperError("Download failed size verification.")
        checksum = entry.checksum
        if checksum is None:
            checksum = ("sha256", self.storage.digest(path=staged, kind="sha256"))
        elif self.storage.digest(path=staged, kind=checksum[0]) != checksum[1]:
            raise KeeperError("Download failed checksum verification.")

        preferred = self.target(entry=entry, path=staged)
        target, unchanged = self.publisher.choose(target=preferred, size=size, checksum=checksum)
        if not unchanged:
            target.parent.mkdir(parents=True, exist_ok=True)
            LocalStorage.check_path(root=self.root, path=target)
            if entry.modified is not None:
                modified = entry.modified
                if modified.tzinfo is None:
                    modified = modified.replace(tzinfo=UTC)
                os.utime(staged, (modified.timestamp(), modified.timestamp()))
            with staged.open("rb") as file:
                os.fsync(file.fileno())
            target, unchanged = self.publisher.publish(
                preferred=preferred, staged=staged, size=size, checksum=checksum
            )
        return target, unchanged, size
