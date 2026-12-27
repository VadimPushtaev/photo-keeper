from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from photo_keeper.chain.upstream_files import UpstreamFiles
from photo_keeper.errors import KeeperError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from photo_keeper._lean_runtime.library import Presence
    from photo_keeper.local.sorted_copy import SortedCopy
    from photo_keeper.remote.rclone import Rclone

from photo_keeper.storage.local_storage import LocalStorage
from photo_keeper.storage.remote_checksum_storage import RemoteChecksumStorage

logger = logging.getLogger(__name__)


class LocalCleanup:
    def __init__(self, *, client: Rclone, upstream: Presence) -> None:
        self.storage = RemoteChecksumStorage(client=client)
        self.upstream = UpstreamFiles(entries=upstream, storage=self.storage)

    def run(self, *, copies: Sequence[SortedCopy], dry_run: bool) -> tuple[int, int, int]:
        """Remove raw originals only when upstream is absent and the monthly copy matches."""
        removed = planned = failures = 0
        for copy in copies:
            try:
                LocalStorage.check_path(root=copy.raw_root, path=copy.raw)
                if self.upstream.contains(
                    path=copy.raw,
                    relative=copy.relative,
                    size=copy.size,
                    checksum=("sha256", copy.digest),
                ):
                    continue
                if not (
                    self.storage.matches(
                        root=copy.raw_root, path=copy.raw, size=copy.size, digest=copy.digest
                    )
                    and self.storage.matches(
                        root=copy.archive_root,
                        path=copy.archive,
                        size=copy.size,
                        digest=copy.digest,
                    )
                ):
                    raise KeeperError("Local input and output files no longer match.")
                if dry_run:
                    planned += 1
                    logger.info("Would delete local input %s", copy.raw)
                else:
                    copy.raw.unlink()
                    removed += 1
                    logger.info("Deleted local input %s", copy.raw)
            except (KeeperError, OSError) as exc:
                failures += 1
                logger.error("Cannot delete raw file %s: %s", copy.raw, exc)
        return removed, planned, failures
