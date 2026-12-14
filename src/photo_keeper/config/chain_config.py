"""Validated configuration for rclone copy chains."""

from dataclasses import dataclass
from pathlib import Path

from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout


@dataclass(frozen=True, kw_only=True)
class ChainConfig:
    name: str
    enabled: bool = False
    source: str | None = None
    destination: Path | None = None
    subdirectory: str = "__raw__"
    recursive: bool = True
    date_source: str = "capture"
    sort_by_month: bool = False
    delete: DeletionConfig = DeletionConfig()
    steps: tuple[StepConfig, ...] = ()

    def resolved_steps(self) -> tuple[StepConfig, ...]:
        if self.steps:
            return self.steps
        if self.source is None or self.destination is None:
            return ()
        raw = Layout(self.destination / "{year}" / self.subdirectory)
        copy = StepConfig(
            kind="copy",
            source=self.source,
            destination=raw,
            recursive=self.recursive,
            date_source=self.date_source,
            delete_source=self.delete.source,
        )
        if not self.sort_by_month:
            return (copy,)
        month = raw.path.parent / "{month}"
        organize = StepConfig(
            kind="organize",
            source="previous",
            destination=Layout(month),
            routes=tuple(
                (key, Layout(month / folder))
                for key, folder in (
                    ("video", "video"),
                    ("png", "screenshot"),
                    ("jpeg_without_camera", "pics"),
                )
            ),
            date_source=self.date_source,
            delete_source=self.delete.raw,
        )
        return (copy, organize)
