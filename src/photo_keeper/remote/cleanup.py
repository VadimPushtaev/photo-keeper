"""Run ordered copy and organize steps and verify their cleanup conditions."""

import logging
from pathlib import Path

from photo_keeper.chain.run_result import RunResult
from photo_keeper.chain.upstream_files import UpstreamFiles
from photo_keeper.config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.remote.archive import RemoteArchive
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.remote_file import RemoteFile

logger = logging.getLogger(__name__)


class RemoteCleanup:
    def __init__(self, *, client: Rclone, step: StepConfig, batch_size: int) -> None:
        self.client = client
        self.step = step
        self.batch_size = batch_size

    def run(
        self,
        *,
        source: str,
        entries: list[RemoteFile],
        result: RunResult,
        dry_run: bool,
        upstream: list[RemoteFile],
    ) -> None:
        archive = RemoteArchive(client=self.client, step=self.step)
        earlier = UpstreamFiles(entries=upstream, storage=archive.storage)
        candidates: list[Path] = []
        eligible = self.step.window.select(entries) if self.step.window else entries
        for entry in eligible:
            try:
                raw = archive.find_existing(entry)
                if raw is None:
                    continue
                assert entry.checksum is not None  # A verified match requires a remote checksum.
                if earlier.contains(
                    path=raw, relative=entry.path, size=entry.size, checksum=entry.checksum
                ):
                    continue
                if dry_run:
                    result.source_delete_planned += 1
                    logger.info(
                        "Would delete source file %s after verifying its output %s", entry.path, raw
                    )
                else:
                    candidates.append(entry.path)
            except (KeeperError, OSError) as exc:
                result.failed += 1
                logger.error(
                    "Cannot verify output copy for source cleanup of %s: %s", entry.path, exc
                )
            if len(candidates) == self.batch_size:
                if not self._delete_batch(source=source, paths=candidates, result=result):
                    return
                candidates = []
        if candidates:
            self._delete_batch(source=source, paths=candidates, result=result)

    def _delete_batch(self, *, source: str, paths: list[Path], result: RunResult) -> bool:
        logger.info("Deleting %d verified files from %s.", len(paths), source)
        try:
            self.client.delete_files(source=source, paths=paths)
        except (KeeperError, OSError) as exc:
            result.failed += 1
            logger.error("Source cleanup failed for %s: %s", source, exc)
            return False
        result.source_deleted += len(paths)
        logger.info("Deleted %d verified source files.", len(paths))
        return True
