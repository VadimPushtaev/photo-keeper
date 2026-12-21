from collections.abc import Sequence
from pathlib import Path

from photo_keeper.bindings.conversions import path_parts
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout

type Parts = list[tuple[bytes, bytes]]
type StepPaths = tuple[Parts | None, tuple[list[Parts], bool]]


def plan_paths(steps: Sequence[StepConfig]) -> list[StepPaths]:
    rows: list[StepPaths] = []
    for step in steps:
        source = None
        if isinstance(step.source, Layout):
            source = step.source.path
        elif step.source != "previous":
            remote, _, folder = step.source.partition(":")
            source = Path(f"{remote}:") / folder.lstrip("/")
        rows.append(
            (
                None if source is None else path_parts(source),
                ([path_parts(out.path) for out in step.outputs], step.delete_source),
            )
        )
    return rows
