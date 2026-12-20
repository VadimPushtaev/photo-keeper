from dataclasses import dataclass

from photo_keeper.bindings.step_values import StepFields, StepOptions
from photo_keeper.layout import Layout


@dataclass(frozen=True, kw_only=True)
class StepConfig(StepFields):
    def __post_init__(self) -> None:
        if (alias := self._options.kind_alias()) is not None:
            object.__setattr__(self, "kind", alias)

    @property
    def _options(self) -> StepOptions:
        return StepOptions(
            kind=self.kind.encode("utf-8", "surrogatepass"), route_count=len(self.routes)
        )

    @property
    def outputs(self) -> tuple[Layout, ...]:
        slots = self._options.output_slots()
        return tuple(self.destination if i is None else self.routes[i][1] for i in slots)
