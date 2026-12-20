from dataclasses import dataclass
from datetime import datetime

from photo_keeper.bindings.timestamps import HostTime

@dataclass(frozen=True, kw_only=True)
class WindowFields:
    modified_from: datetime
    modified_before: datetime

@dataclass(frozen=True)
class WindowBounds:
    start: HostTime
    stop: HostTime
    def includes(self, stamp: HostTime) -> bool | None: ...
    def select_rows(self, stamps: list[HostTime | None]) -> tuple[list[int], int] | None: ...
