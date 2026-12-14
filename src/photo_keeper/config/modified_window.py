"""Validated configuration for rclone copy chains."""

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True, kw_only=True)
class ModifiedWindow:
    modified_from: datetime
    modified_before: datetime

    def includes(self, modified: datetime) -> bool:
        if modified.tzinfo is None:
            modified = modified.replace(tzinfo=UTC)
        return self.modified_from <= modified < self.modified_before
