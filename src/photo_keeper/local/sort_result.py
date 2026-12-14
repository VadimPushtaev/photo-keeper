"""Run local copy and organize steps, and verify their inputs before cleanup."""

from dataclasses import dataclass

from photo_keeper.local.sorted_copy import SortedCopy


@dataclass(kw_only=True)
class SortResult:
    copies: list[SortedCopy]
    sorted: int = 0
    unchanged: int = 0
    planned: int = 0
    failed: int = 0
