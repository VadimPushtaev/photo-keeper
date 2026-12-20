import logging
from dataclasses import dataclass
from datetime import datetime

from photo_keeper.bindings.timestamps import host_time
from photo_keeper.bindings.window_values import WindowBounds, WindowFields
from photo_keeper.remote.remote_file import RemoteFile

logger = logging.getLogger(__name__)


@dataclass(frozen=True, kw_only=True)
class ModifiedWindow(WindowFields):
    @property
    def _bounds(self) -> WindowBounds:
        return WindowBounds(
            start=host_time(self.modified_from), stop=host_time(self.modified_before)
        )

    def _includes(self, modified: datetime) -> bool:
        included = self._bounds.includes(host_time(modified))
        if included is None:
            raise TypeError("can't compare offset-naive and offset-aware datetimes")
        return included

    def select(self, entries: list[RemoteFile]) -> list[RemoteFile]:
        listing = tuple(entries)
        result = self._bounds.select_rows(
            [None if entry.modified is None else host_time(entry.modified) for entry in listing]
        )
        if result is None:
            raise TypeError("can't compare offset-naive and offset-aware datetimes")
        indices, missing = result
        logger.info(
            "Modification window [%s, %s): %d eligible, %d outside, "
            "%d without a modification time.",
            self.modified_from.isoformat(),
            self.modified_before.isoformat(),
            len(indices),
            len(listing) - len(indices) - missing,
            missing,
        )
        return [listing[index] for index in indices]
