"""Validated configuration for rclone copy chains."""

import tomllib
from pathlib import Path, PurePosixPath

from photo_keeper.config.app_config import AppConfig
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_values import ConfigValues
from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.config.step_parser import StepParser


class ConfigLoader:
    @classmethod
    def load(cls, path: Path) -> AppConfig:
        """Read and validate a chain inventory; reject typos and duplicate names."""
        try:
            with path.open("rb") as file:
                data = tomllib.load(file)
        except (OSError, ValueError) as exc:
            raise ConfigError(f"Cannot load {path}: {exc}") from exc

        if "dropbox" in data:
            raise ConfigError("Replace [dropbox] with rclone configuration. See the README.")
        if unknown := data.keys() - {"chains", "rclone"}:
            raise ConfigError(f"Unknown configuration keys: {', '.join(sorted(unknown))}")

        rclone = data.get("rclone", {})
        if not isinstance(rclone, dict):
            raise ConfigError("'rclone' must be a table.")
        if unknown := rclone.keys() - {"config_file"}:
            raise ConfigError(f"Unknown rclone keys: {', '.join(sorted(unknown))}")
        rclone_config = None
        if "config_file" in rclone:
            rclone_config = Path(
                ConfigValues.text(value=rclone["config_file"], label="config_file")
            ).expanduser()
            if not rclone_config.is_absolute():
                rclone_config = path.resolve().parent / rclone_config

        raw_chains = data.get("chains", [])
        if not isinstance(raw_chains, list):
            raise ConfigError("'chains' must be an array of tables ([[chains]]).")

        chains = []
        names: set[str] = set()
        for index, raw_chain in enumerate(raw_chains, start=1):
            label = f"Chain #{index}"
            if not isinstance(raw_chain, dict):
                raise ConfigError(f"{label} must be a table.")
            if unknown := raw_chain.keys() - {
                "name",
                "enabled",
                "source",
                "destination",
                "subdirectory",
                "recursive",
                "date_source",
                "sort_by_month",
                "delete",
                "steps",
            }:
                raise ConfigError(f"{label} has unknown keys: {', '.join(sorted(unknown))}")

            name = ConfigValues.text(value=raw_chain.get("name"), label=f"{label} name")
            if name in names:
                raise ConfigError(f"Duplicate chain name: {name!r}.")

            enabled = raw_chain.get("enabled", False)
            if not isinstance(enabled, bool):
                raise ConfigError(f"{label} 'enabled' must be a boolean.")

            if "steps" in raw_chain:
                if raw_chain.keys() - {"name", "enabled", "steps"}:
                    raise ConfigError(f"{label} cannot mix explicit steps with legacy settings.")
                chains.append(
                    ChainConfig(
                        name=name,
                        enabled=enabled,
                        steps=StepParser.parse(value=raw_chain["steps"], chain_label=label),
                    )
                )
                names.add(name)
                continue

            source = raw_chain.get("source")
            if source is not None:
                source = ConfigValues.remote_source(value=source, label=f"{label} source")

            destination = raw_chain.get("destination")
            if destination is not None:
                destination = Path(
                    ConfigValues.text(value=destination, label=f"{label} destination")
                ).expanduser()
                if not destination.is_absolute():
                    raise ConfigError(f"{label} destination must be an absolute local path.")
            if enabled and (source is None or destination is None):
                raise ConfigError(f"{label}: enabled chains require source and destination.")

            subdirectory = ConfigValues.relative_path(
                value=raw_chain.get("subdirectory", "__raw__"), label="subdirectory"
            )
            recursive = raw_chain.get("recursive", True)
            if not isinstance(recursive, bool):
                raise ConfigError(f"{label} recursive must be a boolean.")
            date_source = raw_chain.get("date_source", "capture")
            if date_source not in ("capture", "modified"):
                raise ConfigError(f"{label} date_source must be 'capture' or 'modified'.")
            sort_by_month = raw_chain.get("sort_by_month", False)
            if not isinstance(sort_by_month, bool):
                raise ConfigError(f"{label} sort_by_month must be a boolean.")
            if sort_by_month and PurePosixPath(subdirectory).name != "__raw__":
                raise ConfigError(
                    f"{label} month sorting requires subdirectory to end in '__raw__'."
                )
            deletion = cls._deletion_settings(value=raw_chain.get("delete", {}), label=label)
            if deletion.source and source is not None and not source.partition(":")[2].strip("/"):
                raise ConfigError(
                    f"{label} source cleanup requires a named folder, not the remote root."
                )

            chains.append(
                ChainConfig(
                    name=name,
                    enabled=enabled,
                    source=source,
                    destination=destination,
                    subdirectory=subdirectory,
                    recursive=recursive,
                    date_source=date_source,
                    sort_by_month=sort_by_month,
                    delete=deletion,
                )
            )
            names.add(name)

        return AppConfig(chains=tuple(chains), rclone_config=rclone_config)

    @staticmethod
    def _deletion_settings(*, value: object, label: str) -> DeletionConfig:
        if not isinstance(value, dict):
            raise ConfigError(f"{label} delete must be a table.")
        for step, enabled in value.items():
            if step not in {"source", "raw", "archive"} or not isinstance(enabled, bool):
                raise ConfigError(
                    f"{label} delete.{step} must be a boolean for source, raw, or archive."
                )
        return DeletionConfig(**value)
