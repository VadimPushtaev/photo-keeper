"""Run local copy and organize steps, and verify their inputs before cleanup."""

import logging
import os
import shutil
import tempfile
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from photo_keeper.config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.local.file_scanner import LocalFileScanner
from photo_keeper.local.local_file import LocalFile
from photo_keeper.local.sort_result import SortResult
from photo_keeper.local.sorted_copy import SortedCopy
from photo_keeper.media.media_reader import MediaReader
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage

logger = logging.getLogger(__name__)
_VIDEO_EXTENSIONS = frozenset(
    {".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm", ".mts", ".m2ts", ".3gp", ".mpg", ".mpeg"}
)


class LocalStepProcessor:
    """Copy or organize local files according to one configured step."""

    def __init__(self, *, step: StepConfig) -> None:
        self.step = step
        self.storage = LocalStorage()

    def run(self, *, sources: Sequence[Layout], dry_run: bool) -> SortResult:
        result = SortResult(copies=[])
        scanner = LocalFileScanner(layouts=sources, recursive=self.step.recursive)
        for item in scanner.files():
            try:
                raw = item.path
                LocalStorage.check_path(root=item.layout.root, path=raw)
                info = raw.stat()
                output, preferred = self._destination(item=item, modified=info.st_mtime)
                digest = self.storage.digest(path=raw, kind="sha256")
                publisher = FilePublisher(root=output.root, storage=self.storage)
                target, unchanged = publisher.choose(
                    target=preferred, size=info.st_size, checksum=("sha256", digest)
                )
                if dry_run and not unchanged:
                    result.planned += 1
                    logger.info("Would %s %s to %s", self.step.kind, raw, target)
                    continue

                copy = SortedCopy(
                    raw=raw,
                    relative=item.relative,
                    archive=preferred,
                    size=info.st_size,
                    digest=digest,
                    raw_root=item.layout.root,
                    archive_root=output.root,
                )
                if not unchanged:
                    target, unchanged = self._copy_original(
                        copy=copy, mtime_ns=info.st_mtime_ns, publisher=publisher
                    )
                result.copies.append(replace(copy, archive=target))
                if unchanged:
                    result.unchanged += 1
                else:
                    result.sorted += 1
                    logger.info(
                        "%s %s to %s",
                        "Organized" if self.step.kind == "organize" else "Copied",
                        raw,
                        target,
                    )
            except (KeeperError, OSError) as exc:
                result.failed += 1
                logger.error("Cannot %s %s: %s", self.step.kind, item.path, exc)
        return result

    def _destination(self, *, item: LocalFile, modified: float) -> tuple[Layout, Path]:
        extension = item.path.suffix.lower()
        routes = dict(self.step.routes)
        inspect_camera = extension in {".jpg", ".jpeg"} and "jpeg_without_camera" in routes
        inspect_date = self.step.date_source == "capture" and any(
            layout.fields for layout in self.step.outputs
        )
        media = MediaReader.read(item.path) if inspect_camera or inspect_date else None
        captured = media.capture_date if media and inspect_date else None
        stamp = captured or datetime.fromtimestamp(modified, UTC)
        output = self.step.destination
        if extension in _VIDEO_EXTENSIONS:
            output = routes.get("video", output)
        elif extension == ".png":
            output = routes.get("png", output)
        elif inspect_camera and media is not None and not media.has_camera:
            output = routes["jpeg_without_camera"]
        year = item.folder.year if item.folder.year is not None else stamp.year
        month = item.folder.month if item.folder.month is not None else stamp.month
        return output, output.render(year, month) / item.relative

    def _copy_original(
        self, *, copy: SortedCopy, mtime_ns: int, publisher: FilePublisher
    ) -> tuple[Path, bool]:
        copy.archive.parent.mkdir(parents=True, exist_ok=True)
        LocalStorage.check_path(root=copy.archive_root, path=copy.archive)
        with tempfile.NamedTemporaryFile(
            prefix=".photo-keeper-", dir=copy.archive.parent
        ) as staged:
            tmp = Path(staged.name)
            with copy.raw.open("rb") as source:
                shutil.copyfileobj(source, staged, length=1024 * 1024)
            staged.flush()
            if not self.storage.matches(
                root=copy.archive_root, path=tmp, size=copy.size, digest=copy.digest
            ):
                raise KeeperError("Local input changed or the output failed verification.")
            os.utime(tmp, ns=(mtime_ns, mtime_ns))
            os.fsync(staged.fileno())
            return publisher.publish(
                preferred=copy.archive,
                staged=tmp,
                size=copy.size,
                checksum=("sha256", copy.digest),
            )
