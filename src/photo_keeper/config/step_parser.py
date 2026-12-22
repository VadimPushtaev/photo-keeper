from datetime import datetime
from pathlib import Path
from sys import float_info

from photo_keeper.bindings.library import FIELDS, library
from photo_keeper.bindings.plan_paths import plan_paths
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_values import ConfigValues, TomlValue
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout


class StepParser:
    @classmethod
    def parse(cls, *, value: TomlValue, chain_label: str) -> tuple[StepConfig, ...]:
        if not isinstance(value, list) or not value:
            raise ConfigError(f"{chain_label} steps must be a nonempty array of tables.")
        steps: list[StepConfig] = []
        try:
            for number, table in enumerate(value, start=1):
                label = f"{chain_label} step {number}"
                steps.append(cls._step(table=table, label=label, has_previous=bool(steps)))
        except ConfigError:
            # An earlier overlap takes precedence over a malformed later step.
            cls._check_paths(steps=steps, chain_label=chain_label)
            raise
        cls._check_paths(steps=steps, chain_label=chain_label)
        return tuple(steps)

    @staticmethod
    def _check_paths(*, steps: list[StepConfig], chain_label: str) -> None:
        number = library.first_plan_overlap(plan_paths(steps))
        if number is not None:
            raise ConfigError(
                f"{chain_label} step {number} output overlaps an input or another step's output."
            )

    @classmethod
    def _step(cls, *, table: TomlValue, label: str, has_previous: bool) -> StepConfig:
        if not isinstance(table, dict):
            raise ConfigError(f"{label} must be a table.")
        if unknown := set(table) - {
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
        if not isinstance(kind, str) or kind not in ("copy", "organize", "sort"):
            raise ConfigError(f"{label} type must be 'copy' or 'organize'.")
        source = cls._source(
            source_value=table.get("from"), kind=kind, has_previous=has_previous, label=label
        )
        destination = cls._layout(value=table.get("to"), label=f"{label} to")
        routes = cls._routes(
            routes_value=table.get("routes", {}), kind=kind, destination=destination, label=label
        )
        recursive, delete = table.get("recursive", True), table.get("delete_source", False)
        if not isinstance(recursive, bool) or not isinstance(delete, bool):
            raise ConfigError(f"{label} recursive and delete_source must be booleans.")
        remote_source = source if isinstance(source, str) and source != "previous" else None
        if delete and remote_source is not None and not remote_source.partition(":")[2].strip("/"):
            raise ConfigError(
                f"{label} source cleanup requires a named folder, not the remote root."
            )
        date_source = table.get("date_source", "capture")
        if not isinstance(date_source, str) or date_source not in ("capture", "modified"):
            raise ConfigError(f"{label} date_source must be 'capture' or 'modified'.")
        window = None
        if "window" in table:
            if not remote_source:
                raise ConfigError(f"{label} window requires a copy step with from.rclone.")
            window = cls._window_bounds(value=table["window"], label=label)
        request_rate = cls._request_rate(
            request_rate=table.get("requests_per_second"), remote_source=remote_source, label=label
        )
        try:
            return StepConfig(
                kind=kind,
                source=source,
                destination=destination,
                routes=routes,
                recursive=recursive,
                date_source=date_source,
                delete_source=delete,
                window=window,
                requests_per_second=request_rate,
            )
        except ConfigError as exc:
            raise ConfigError(f"{label} {exc}") from exc

    @classmethod
    def _source(
        cls, *, source_value: TomlValue | None, kind: str, has_previous: bool, label: str
    ) -> str | Layout:
        if source_value == "previous" and has_previous:
            return "previous"
        if isinstance(source_value, dict) and source_value.keys() == {"local"}:
            return cls._layout(value=source_value["local"], label=f"{label} from.local")
        if kind == "copy" and isinstance(source_value, dict) and source_value.keys() == {"rclone"}:
            return ConfigValues.remote_source(
                value=source_value["rclone"], label=f"{label} from.rclone"
            )
        raise ConfigError(
            f"{label} needs from.local, from.rclone for copy, or 'previous' after step 1."
        )

    @classmethod
    def _routes(
        cls, *, routes_value: TomlValue, kind: str, destination: Layout, label: str
    ) -> tuple[tuple[str, Layout], ...]:
        if not isinstance(routes_value, dict) or (kind == "copy" and routes_value):
            raise ConfigError(f"{label} routes must be a table on an organize step.")
        routes = []
        for key, route_value in routes_value.items():
            if key not in {"video", "png", "jpeg_without_camera"}:
                raise ConfigError(f"{label} has an unknown route {key!r}.")
            layout = cls._layout(
                value=route_value, label=f"{label} routes.{key}", relative_to=destination.path
            )
            if layout.path.is_relative_to(destination.path):
                layout = Layout(layout.path, base=destination.root)
            routes.append((key, layout))
        return tuple(routes)

    @staticmethod
    def _request_rate(
        *, request_rate: TomlValue | None, remote_source: str | None, label: str
    ) -> float | None:
        if request_rate is not None:
            if not remote_source:
                raise ConfigError(
                    f"{label} requests_per_second requires a copy step with from.rclone."
                )
            if (
                not isinstance(request_rate, (int, float))
                or isinstance(request_rate, bool)
                or not 0 < request_rate <= float_info.max
            ):
                raise ConfigError(f"{label} requests_per_second must be a positive finite number.")
        return request_rate

    @staticmethod
    def _layout(*, value: object, label: str, relative_to: Path | None = None) -> Layout:
        text = ConfigValues.text(value=value, label=label)
        try:
            path = Path(text).expanduser()
        except (RuntimeError, UnicodeEncodeError) as exc:
            raise ConfigError(f"{label} cannot resolve the home directory in {text!r}.") from exc
        if relative_to is not None and not path.is_absolute():
            path = relative_to / ConfigValues.relative_path(value=text, label="route")
            text = ConfigValues.text(value=str(path), label=label)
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
    def _window_bounds(*, value: TomlValue, label: str) -> tuple[datetime, datetime]:
        if not isinstance(value, dict) or value.keys() != {"modified_from", "modified_before"}:
            raise ConfigError(f"{label} window requires modified_from and modified_before.")
        start, end = value["modified_from"], value["modified_before"]
        if not isinstance(start, datetime) or not isinstance(end, datetime):
            raise ConfigError(f"{label} window boundaries must be TOML datetimes with UTC offsets.")
        return start, end
