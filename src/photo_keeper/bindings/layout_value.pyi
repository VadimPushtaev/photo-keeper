from dataclasses import dataclass
from pathlib import Path

from photo_keeper.bindings.folder import Folder

@dataclass(frozen=True)
class LayoutValue:
    path: Path
    base: Path | None = None
    @property
    def root(self) -> Path: ...
    @property
    def fields(self) -> frozenset[str]: ...
    def overlaps(self, other: LayoutValue) -> bool: ...
    def render(self, year: int, month: int) -> Path: ...

def folder_rows(layout: LayoutValue, /) -> tuple[list[Folder], str | BaseException | None]: ...
