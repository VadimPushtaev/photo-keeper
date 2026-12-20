from dataclasses import dataclass
from datetime import datetime

from photo_keeper.bindings.timestamps import HostTime
from photo_keeper.layout import Layout

@dataclass(frozen=True, kw_only=True)
class StepFields:
    kind: str
    source: str | Layout
    destination: Layout
    routes: tuple[tuple[str, Layout], ...] = ()
    recursive: bool = True
    date_source: str = "capture"
    delete_source: bool = False
    window: tuple[datetime, datetime] | None = None
    requests_per_second: float | None = None

@dataclass(frozen=True)
class StepOptions:
    kind: bytes
    route_count: int
    bounds: tuple[HostTime, HostTime] | None
    def validate(self) -> tuple[str | None, str | None]: ...
    def output_slots(self) -> list[int | None]: ...
    def select_rows(self, stamps: list[HostTime | None]) -> tuple[list[int] | None, int] | None: ...
