"""Validated configuration for rclone copy chains."""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime

from photo_keeper.remote.remote_file import RemoteFile

logger = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class ModifiedWindow:
    modified_from: datetime
    modified_before: datetime

    def _includes(self, modified: datetime) -> bool:
        if modified.tzinfo is None:
            modified = modified.replace(tzinfo=UTC)
        return self.modified_from <= modified < self.modified_before

    def select(self, entries: list[RemoteFile]) -> list[RemoteFile]:
        eligible = []
        missing = 0
        for entry in entries:
            if entry.modified is None:
                missing += 1
            elif self._includes(entry.modified):
                eligible.append(entry)
        logger.info(
            "Modification window [%s, %s): %d eligible, %d outside, "
            "%d without a modification time.",
            self.modified_from.isoformat(),
            self.modified_before.isoformat(),
            len(eligible),
            len(entries) - len(eligible) - missing,
            missing,
        )
        return eligible
