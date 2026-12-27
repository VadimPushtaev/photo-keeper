from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING

from photo_keeper.bindings.step_values import StepFields, StepOptions
from photo_keeper.bindings.timestamps import host_time
from photo_keeper.config.config_error import ConfigError

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import RemotePlan
    from photo_keeper.layout import Layout


@dataclass(frozen=True, kw_only=True)
class StepConfig(StepFields):
    def __post_init__(self) -> None:
        error, alias = self._options.validate()
        if error is not None:
            raise ConfigError(error)
        if alias is not None:
            object.__setattr__(self, "kind", alias)

    @property
    def _options(self) -> StepOptions:
        match self.window:
            case None:
                bounds = None
            case tuple((datetime() as start, datetime() as stop)):
                bounds = host_time(start), host_time(stop)
            case _:
                raise ConfigError("window must be a tuple of two datetimes")
        return StepOptions(
            kind=self.kind.encode("utf-8", "surrogatepass"),
            route_count=len(self.routes),
            bounds=bounds,
        )

    @property
    def outputs(self) -> tuple[Layout, ...]:
        slots = self._options.output_slots()
        return tuple(self.destination if i is None else self.routes[i][1] for i in slots)

    def remote_plan(self, *, batch_size: int) -> RemotePlan:
        return self.destination.remote_plan(
            capture=self.date_source == "capture",
            batch_size=batch_size,
            bounds=self._options.bounds,
        )
