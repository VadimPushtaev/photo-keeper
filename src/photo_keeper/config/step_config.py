"""Validated configuration for rclone copy chains."""

from dataclasses import dataclass

from photo_keeper.config.modified_window import ModifiedWindow
from photo_keeper.layout import Layout


@dataclass(frozen=True, kw_only=True)
class StepConfig:
    kind: str
    source: str | Layout  # An rclone remote, a local layout, or "previous".
    destination: Layout
    routes: tuple[tuple[str, Layout], ...] = ()
    recursive: bool = True
    date_source: str = "capture"
    delete_source: bool = False
    window: ModifiedWindow | None = None
    requests_per_second: float | None = None

    def __post_init__(self) -> None:
        if self.kind == "sort":
            object.__setattr__(self, "kind", "organize")

    @property
    def outputs(self) -> tuple[Layout, ...]:
        return (self.destination, *(layout for _, layout in self.routes))
