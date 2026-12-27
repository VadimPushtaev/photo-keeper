from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from photo_keeper.local.file_scanner import LocalFileScanner

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing
    from photo_keeper.config.step_config import StepConfig
    from photo_keeper.layout import Layout
    from photo_keeper.local.sorted_copy import SortedCopy
    from photo_keeper.remote.rclone import Rclone


@dataclass(kw_only=True)
class ExecutedStep:
    step: StepConfig
    source: str | tuple[Layout, ...]
    client: Rclone
    remote_files: Listing | None = None
    local_copies: list[SortedCopy] | None = None

    def snapshot(self, *, dry_run: bool) -> Listing:
        if isinstance(self.source, str):
            if dry_run and self.remote_files is not None:
                return self.remote_files
            return self.client.list_files(source=self.source, recursive=self.step.recursive)
        return LocalFileScanner(layouts=self.source, recursive=self.step.recursive).snapshot()
