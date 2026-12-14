from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Folder:
    path: Path
    year: int | None = None
    month: int | None = None
