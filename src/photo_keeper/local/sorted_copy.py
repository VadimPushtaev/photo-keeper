from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, kw_only=True)
class SortedCopy:
    raw: Path
    relative: Path
    archive: Path
    size: int
    digest: str
    raw_root: Path
    archive_root: Path
