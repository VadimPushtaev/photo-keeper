from dataclasses import dataclass

from photo_keeper.local.sort_result import SortResult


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

    def record_local(self, *, kind: str, copies: SortResult) -> None:
        self.failed += copies.failed
        if kind == "organize":
            self.sorted += copies.sorted
            self.sort_unchanged += copies.unchanged
            self.sort_planned += copies.planned
        else:
            self.copied += copies.sorted
            self.unchanged += copies.unchanged
            self.planned += copies.planned
