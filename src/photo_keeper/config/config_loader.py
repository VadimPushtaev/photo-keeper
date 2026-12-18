import tomllib
from pathlib import Path, PurePosixPath

from photo_keeper.config.app_config import AppConfig
from photo_keeper.config.chain_config import ChainConfig
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_values import ConfigValues, TomlValue
from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.config.step_parser import StepParser


class ConfigLoader:
    @classmethod
    def load(cls, path: Path) -> AppConfig:
        """Read and validate a chain inventory; reject typos and duplicate names."""
        try:
            with path.open("rb") as file:
                data: dict[str, TomlValue] = tomllib.load(file)
        except (OSError, ValueError) as exc:
            raise ConfigError(f"Cannot load {path}: {exc}") from exc

        if "dropbox" in data:
            raise ConfigError("Replace [dropbox] with rclone configuration. See the README.")
        if unknown := set(data) - {"chains", "rclone"}:
            raise ConfigError(f"Unknown configuration keys: {', '.join(sorted(unknown))}")

        rclone_config = cls._rclone_config(rclone=data.get("rclone", {}), config_path=path)
        raw_chains = data.get("chains", [])
        if not isinstance(raw_chains, list):
            raise ConfigError("'chains' must be an array of tables ([[chains]]).")

        chains = []
        names: set[str] = set()
        for index, raw_chain in enumerate(raw_chains, start=1):
            chain = cls._chain(raw_chain=raw_chain, label=f"Chain #{index}", names=names)
            chains.append(chain)
            names.add(chain.name)

        return AppConfig(chains=tuple(chains), rclone_config=rclone_config)

    @staticmethod
    def _rclone_config(*, rclone: TomlValue, config_path: Path) -> Path | None:
        if not isinstance(rclone, dict):
            raise ConfigError("'rclone' must be a table.")
        if unknown := set(rclone) - {"config_file"}:
            raise ConfigError(f"Unknown rclone keys: {', '.join(sorted(unknown))}")
        if "config_file" not in rclone:
            return None
        path = Path(
            ConfigValues.text(value=rclone["config_file"], label="config_file")
        ).expanduser()
        return path if path.is_absolute() else config_path.resolve().parent / path

    @classmethod
    def _chain(cls, *, raw_chain: TomlValue, label: str, names: set[str]) -> ChainConfig:
        if not isinstance(raw_chain, dict):
            raise ConfigError(f"{label} must be a table.")
        if unknown := set(raw_chain) - {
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
            if set(raw_chain) - {"name", "enabled", "steps"}:
                raise ConfigError(f"{label} cannot mix explicit steps with legacy settings.")
            return ChainConfig(
                name=name,
                enabled=enabled,
                steps=StepParser.parse(value=raw_chain["steps"], chain_label=label),
            )
        return cls._legacy_chain(raw_chain=raw_chain, name=name, enabled=enabled, label=label)

    @classmethod
    def _legacy_chain(
        cls, *, raw_chain: dict[str, TomlValue], name: str, enabled: bool, label: str
    ) -> ChainConfig:
        source_value = raw_chain.get("source")
        source = (
            None
            if source_value is None
            else ConfigValues.remote_source(value=source_value, label=f"{label} source")
        )

        destination = cls._destination(value=raw_chain.get("destination"), label=label)
        if enabled and (source is None or destination is None):
            raise ConfigError(f"{label}: enabled chains require source and destination.")

        subdirectory = ConfigValues.relative_path(
            value=raw_chain.get("subdirectory", "__raw__"), label="subdirectory"
        )
        recursive = raw_chain.get("recursive", True)
        if not isinstance(recursive, bool):
            raise ConfigError(f"{label} recursive must be a boolean.")
        date_source = raw_chain.get("date_source", "capture")
        if not isinstance(date_source, str) or date_source not in ("capture", "modified"):
            raise ConfigError(f"{label} date_source must be 'capture' or 'modified'.")
        sort_by_month = raw_chain.get("sort_by_month", False)
        if not isinstance(sort_by_month, bool):
            raise ConfigError(f"{label} sort_by_month must be a boolean.")
        if sort_by_month and PurePosixPath(subdirectory).name != "__raw__":
            raise ConfigError(f"{label} month sorting requires subdirectory to end in '__raw__'.")
        deletion = cls._deletion_settings(value=raw_chain.get("delete", {}), label=label)
        if deletion.source and source is not None and not source.partition(":")[2].strip("/"):
            raise ConfigError(
                f"{label} source cleanup requires a named folder, not the remote root."
            )

        return ChainConfig(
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

    @staticmethod
    def _destination(*, value: TomlValue | None, label: str) -> Path | None:
        if value is None:
            return None
        path = Path(ConfigValues.text(value=value, label=f"{label} destination")).expanduser()
        if not path.is_absolute():
            raise ConfigError(f"{label} destination must be an absolute local path.")
        return path

    @staticmethod
    def _deletion_settings(*, value: TomlValue, label: str) -> DeletionConfig:
        if not isinstance(value, dict):
            raise ConfigError(f"{label} delete must be a table.")
        flags: dict[str, bool] = {}
        for step, enabled in value.items():
            if step not in {"source", "raw", "archive"} or not isinstance(enabled, bool):
                raise ConfigError(
                    f"{label} delete.{step} must be a boolean for source, raw, or archive."
                )
            flags[step] = enabled
        return DeletionConfig(**flags)
