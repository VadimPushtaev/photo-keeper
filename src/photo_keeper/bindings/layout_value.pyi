from dataclasses import dataclass
from pathlib import Path

from photo_keeper._lean_runtime.library import ScanPlan

@dataclass(frozen=True)
class LayoutValue:
    path: Path
    base: Path | None = None
    @property
    def root(self) -> Path: ...
    @property
    def fields(self) -> frozenset[str]: ...
    def render(self, year: int, month: int) -> Path: ...
    def file_destination(
        self, *, plan: ScanPlan, slot: int, year: int, month: int, relative: Path
    ) -> Path: ...

def discover_plan(
    layout: LayoutValue, previous: ScanPlan | None, /
) -> tuple[ScanPlan, str | BaseException | None]: ...
