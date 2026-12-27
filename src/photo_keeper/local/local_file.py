from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from photo_keeper._lean_runtime.library import ScanPlan
    from photo_keeper.layout import Layout


@dataclass(frozen=True, kw_only=True)
class LocalFile:
    root: Path
    path: Path
    relative: Path
    plan: ScanPlan
    slot: int

    def destination(self, *, output: Layout, year: int, month: int) -> Path:
        directory = output.destination_directory(
            plan=self.plan, slot=self.slot, year=year, month=month
        )
        return directory / self.relative
