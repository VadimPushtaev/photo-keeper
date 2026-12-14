from dataclasses import dataclass


@dataclass(kw_only=True)
class RunResult:
    copied: int = 0
    unchanged: int = 0
    planned: int = 0
    failed: int = 0
    sorted: int = 0
    sort_unchanged: int = 0
    sort_planned: int = 0
    source_deleted: int = 0
    raw_deleted: int = 0
    source_delete_planned: int = 0
    raw_delete_planned: int = 0
