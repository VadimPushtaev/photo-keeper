import logging
import tempfile
from itertools import batched
from pathlib import Path

from photo_keeper.chain.run_result import RunResult
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.remote.archive import RemoteArchive
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.local_storage import LocalStorage

logger = logging.getLogger(__name__)
_BINARY_UNIT = 1024


class RemoteStepProcessor:
    def __init__(self, *, client: Rclone, step: StepConfig, batch_size: int) -> None:
        self.client = client
        self.step = step
        self.batch_size = batch_size

    def run(self, *, source: str, result: RunResult, dry_run: bool) -> list[RemoteFile]:
        archive = RemoteArchive(client=self.client, step=self.step)
        pending = []
        upstream = self.client.list_files(source=source, recursive=self.step.recursive)
        # Keep the full listing for presence checks by downstream cleanup.
        eligible = self.step.window.select(upstream) if self.step.window else upstream
        for entry in eligible:
            try:
                existing = archive.find_existing(entry)
                if existing is not None:
                    result.unchanged += 1
                    logger.info(
                        "Already verified: %s (%s)", existing, self._format_size(entry.size)
                    )
                elif dry_run:
                    if self.step.date_source == "capture" and self.step.destination.fields:
                        precision = "date" if "{month}" in self.step.destination.fields else "year"
                        logger.info(
                            "Would download %s (%s) to check its capture %s.",
                            entry.path,
                            self._format_size(entry.size),
                            precision,
                        )
                    else:
                        target = archive.target(entry=entry, path=archive.root)
                        logger.info(
                            "Would check and copy %s (%s) into %s",
                            entry.path,
                            self._format_size(entry.size),
                            target.parent,
                        )
                    result.planned += 1
                else:
                    pending.append(entry)
            except (KeeperError, OSError) as exc:
                result.failed += 1
                logger.error("Cannot copy %s: %s", entry.path, exc)

        batch_count = (len(pending) + self.batch_size - 1) // self.batch_size
        for number, batch in enumerate(batched(pending, self.batch_size), start=1):
            self._log_batch(entries=batch, number=number, count=batch_count)
            self._copy_batch(archive=archive, source=source, entries=batch, result=result)
        return upstream

    def _copy_batch(
        self,
        *,
        archive: RemoteArchive,
        source: str,
        entries: tuple[RemoteFile, ...],
        result: RunResult,
    ) -> None:
        with tempfile.TemporaryDirectory(prefix=".photo-keeper-", dir=archive.root) as folder:
            staging = Path(folder)
            batch_failed = False
            try:
                self.client.download_batch(source=source, entries=entries, target=staging)
            except KeeperError as exc:
                batch_failed = True
                logger.warning("rclone batch reported an error: %s", exc)

            logger.info("Verifying and filing the downloaded batch.")
            for entry in entries:
                try:
                    # A failed transfer can leave a staged file behind. Match the listed
                    # checksum before publishing from a failed batch.
                    if batch_failed and entry.checksum is None:
                        raise KeeperError(
                            "Cannot verify this file after a failed "
                            "batch without a remote checksum."
                        )
                    staged = staging / entry.path
                    LocalStorage.check_path(root=staging, path=staged)
                    target, unchanged, size = archive.publish(entry=entry, staged=staged)
                    if unchanged:
                        result.unchanged += 1
                        logger.info("Already verified: %s (%s)", target, self._format_size(size))
                    else:
                        result.copied += 1
                        logger.info(
                            "Copied %s (%s) to %s", entry.path, self._format_size(size), target
                        )
                except (KeeperError, OSError) as exc:
                    result.failed += 1
                    logger.error("Cannot copy %s: %s", entry.path, exc)

    def _log_batch(self, *, entries: tuple[RemoteFile, ...], number: int, count: int) -> None:
        known = [entry for entry in entries if entry.size >= 0]
        file_count = f"{len(entries)} {'file' if len(entries) == 1 else 'files'}"
        if not known:
            logger.info("Downloading batch %d/%d (%s, size unknown).", number, count, file_count)
            return
        total = self._format_size(sum(entry.size for entry in known))
        unknown = len(entries) - len(known)
        if unknown:
            total += f" listed, {unknown} with unknown size"

        def listed_size(entry: RemoteFile) -> int:
            return entry.size

        largest = max(known, key=listed_size)
        logger.info(
            "Downloading batch %d/%d (%s, %s). Largest listed file is %s (%s).",
            number,
            count,
            file_count,
            total,
            largest.path,
            self._format_size(largest.size),
        )

    @staticmethod
    def _format_size(size: int) -> str:
        if size < 0:
            return "unknown size"
        if size < _BINARY_UNIT:
            return f"{size} B"
        scaled = size / _BINARY_UNIT
        for unit in ("KiB", "MiB", "GiB", "TiB", "PiB"):
            if scaled < _BINARY_UNIT:
                return f"{scaled:.1f} {unit}"
            scaled /= _BINARY_UNIT
        return f"{scaled:.1f} EiB"
