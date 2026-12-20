from dataclasses import dataclass

from photo_keeper.config.modified_window import ModifiedWindow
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
    window: ModifiedWindow | None = None
    requests_per_second: float | None = None

@dataclass(frozen=True)
class StepOptions:
    kind: bytes
    route_count: int
    def kind_alias(self) -> str | None: ...
    def output_slots(self) -> list[int | None]: ...
