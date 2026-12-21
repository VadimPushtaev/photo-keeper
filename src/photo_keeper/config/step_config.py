import logging
from dataclasses import dataclass
from datetime import datetime

from photo_keeper.bindings.step_values import StepFields, StepOptions
from photo_keeper.bindings.timestamps import host_time
from photo_keeper.config.config_error import ConfigError
from photo_keeper.layout import Layout
from photo_keeper.remote.remote_file import RemoteFile

logger = logging.getLogger(__name__)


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

    def select_remote_files(self, entries: list[RemoteFile]) -> list[RemoteFile]:
        # Encode and resolve positions against the same snapshot. Unrestricted steps need none.
        listing = tuple(entries) if self.window is not None else ()
        result = self._options.select_rows(
            [None if entry.modified is None else host_time(entry.modified) for entry in listing]
        )
        if result is None:
            raise TypeError("can't compare offset-naive and offset-aware datetimes")
        indices, missing = result
        if indices is None:
            return entries
        if self.window is not None:
            start, stop = self.window
            logger.info(
                "Modification window [%s, %s): %d eligible, %d outside, "
                "%d without a modification time.",
                start.isoformat(),
                stop.isoformat(),
                len(indices),
                len(listing) - len(indices) - missing,
                missing,
            )
        return [listing[index] for index in indices]
