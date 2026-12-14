"""Validated configuration for rclone copy chains."""

from datetime import datetime
from pathlib import Path
from sys import float_info

from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_values import ConfigValues
from photo_keeper.config.modified_window import ModifiedWindow
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import FIELDS, Layout


class StepParser:
    @classmethod
    def parse(cls, *, value: object, chain_label: str) -> tuple[StepConfig, ...]:
        if not isinstance(value, list) or not value:
            raise ConfigError(f"{chain_label} steps must be a nonempty array of tables.")
        steps = []
        protected: list[Layout] = []
        for number, table in enumerate(value, start=1):
            label = f"{chain_label} step {number}"
            if not isinstance(table, dict):
                raise ConfigError(f"{label} must be a table.")
            if unknown := table.keys() - {
                "type",
                "from",
                "to",
                "routes",
                "recursive",
                "date_source",
                "delete_source",
                "window",
                "requests_per_second",
            }:
                raise ConfigError(f"{label} has unknown keys: {', '.join(sorted(unknown))}")
            kind = table.get("type")
            if kind not in ("copy", "organize", "sort"):
                raise ConfigError(f"{label} type must be 'copy' or 'organize'.")
            source_value = table.get("from")
            if source_value == "previous" and steps:
                source = "previous"
            elif isinstance(source_value, dict) and source_value.keys() == {"local"}:
                source = cls._layout(value=source_value["local"], label=f"{label} from.local")
                protected.append(source)
            elif (
                kind == "copy"
                and isinstance(source_value, dict)
                and source_value.keys() == {"rclone"}
            ):
                source = ConfigValues.remote_source(
                    value=source_value["rclone"], label=f"{label} from.rclone"
                )
            else:
                raise ConfigError(
                    f"{label} needs from.local, from.rclone for copy, or 'previous' after step 1."
                )
            destination = cls._layout(value=table.get("to"), label=f"{label} to")
            routes_value = table.get("routes", {})
            if not isinstance(routes_value, dict) or (kind == "copy" and routes_value):
                raise ConfigError(f"{label} routes must be a table on an organize step.")
            routes = []
            for key, value in routes_value.items():
                if key not in {"video", "png", "jpeg_without_camera"}:
                    raise ConfigError(f"{label} has an unknown route {key!r}.")
                route = ConfigValues.text(value=value, label=f"{label} routes.{key}")
                path = (
                    route
                    if Path(route).expanduser().is_absolute()
                    else str(
                        destination.path / ConfigValues.relative_path(value=route, label="route")
                    )
                )
                layout = cls._layout(value=path, label=f"{label} routes.{key}")
                if layout.path.is_relative_to(destination.path):
                    layout = Layout(layout.path, base=destination.root)
                routes.append((key, layout))
            recursive, delete = table.get("recursive", True), table.get("delete_source", False)
            if not isinstance(recursive, bool) or not isinstance(delete, bool):
                raise ConfigError(f"{label} recursive and delete_source must be booleans.")
            remote_source = isinstance(source, str) and source != "previous"
            if delete and remote_source and not source.partition(":")[2].strip("/"):
                raise ConfigError(
                    f"{label} source cleanup requires a named folder, not the remote root."
                )
            date_source = table.get("date_source", "capture")
            if date_source not in ("capture", "modified"):
                raise ConfigError(f"{label} date_source must be 'capture' or 'modified'.")
            window = None
            if "window" in table:
                if not remote_source:
                    raise ConfigError(f"{label} window requires a copy step with from.rclone.")
                window = cls._modified_window(value=table["window"], label=label)
            request_rate = table.get("requests_per_second")
            if request_rate is not None:
                if not remote_source:
                    raise ConfigError(
                        f"{label} requests_per_second requires a copy step with from.rclone."
                    )
                if type(request_rate) not in (int, float) or not 0 < request_rate <= float_info.max:
                    raise ConfigError(
                        f"{label} requests_per_second must be a positive finite number."
                    )
            step = StepConfig(
                kind=kind,
                source=source,
                destination=destination,
                routes=tuple(routes),
                recursive=recursive,
                date_source=date_source,
                delete_source=delete,
                window=window,
                requests_per_second=request_rate,
            )
            if any(output.overlaps(other) for output in step.outputs for other in protected):
                raise ConfigError(f"{label} output overlaps an input or another step's output.")
            protected.extend(step.outputs)
            steps.append(step)
        return tuple(steps)

    @staticmethod
    def _layout(*, value: object, label: str) -> Layout:
        text = ConfigValues.text(value=value, label=label)
        path = Path(text).expanduser()
        if not path.is_absolute() or path == Path("/") or "\\" in text or ":" in text:
            raise ConfigError(f"{label} must be an absolute local folder.")
        seen = set()
        for part in path.parts:
            if (
                part == ".."
                or (("{" in part or "}" in part) and part not in FIELDS)
                or part in seen
            ):
                raise ConfigError(f"{label} uses an invalid folder or date placeholder.")
            if part in FIELDS:
                seen.add(part)
        return Layout(path)

    @staticmethod
    def _modified_window(*, value: object, label: str) -> ModifiedWindow:
        if not isinstance(value, dict) or value.keys() != {"modified_from", "modified_before"}:
            raise ConfigError(f"{label} window requires modified_from and modified_before.")
        start, end = value["modified_from"], value["modified_before"]
        if not all(
            isinstance(stamp, datetime) and stamp.tzinfo is not None for stamp in (start, end)
        ):
            raise ConfigError(f"{label} window boundaries must be TOML datetimes with UTC offsets.")
        if start >= end:
            raise ConfigError(f"{label} window modified_from must precede modified_before.")
        return ModifiedWindow(modified_from=start, modified_before=end)
