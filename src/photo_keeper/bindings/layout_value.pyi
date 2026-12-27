from dataclasses import dataclass
from pathlib import Path

from photo_keeper._lean_runtime.library import RemotePlan, ScanPlan
from photo_keeper.bindings.timestamps import HostTime

@dataclass(frozen=True)
class LayoutValue:
    path: Path
    base: Path | None = None
    @property
    def root(self) -> Path: ...
    @property
    def fields(self) -> frozenset[str]: ...
    def remote_plan(
        self, *, capture: bool, batch_size: int, bounds: tuple[HostTime, HostTime] | None
    ) -> RemotePlan: ...
    def render(self, year: int, month: int) -> Path: ...
    def destination_directory(
        self, *, plan: ScanPlan, slot: int, year: int, month: int
    ) -> Path: ...

def discover_plan(
    layout: LayoutValue, previous: ScanPlan | None, /
) -> tuple[ScanPlan, str | BaseException | None]: ...
