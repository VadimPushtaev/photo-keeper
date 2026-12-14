import re
from datetime import date, time
from pathlib import PurePosixPath

from photo_keeper.config.config_error import ConfigError
from photo_keeper.remote.rclone import HOLD_FOLDER

type TomlValue = str | int | float | date | time | list[TomlValue] | dict[str, TomlValue]


class ConfigValues:
    @staticmethod
    def text(*, value: object, label: str) -> str:
        if not isinstance(value, str) or not value.strip() or value != value.strip():
            raise ConfigError(
                f"{label} must be a nonempty name or path without surrounding whitespace."
            )
        if any(ord(char) < 32 for char in value):
            raise ConfigError(f"{label} must not contain control characters.")
        return value

    @classmethod
    def relative_path(cls, *, value: object, label: str) -> str:
        value = cls.text(value=value, label=label)
        if (
            PurePosixPath(value).is_absolute()
            or "\\" in value
            or ":" in value
            or any(part in {"", ".", ".."} for part in value.split("/"))
        ):
            raise ConfigError(
                f"{label} must be a relative path without empty, '.' or '..' components."
            )
        return value

    @classmethod
    def remote_source(cls, *, value: object, label: str) -> str:
        source = cls.text(value=value, label=label)
        remote, separator, folder = source.partition(":")
        if not separator or not re.fullmatch(r"[\w][\w .-]*", remote) or remote.endswith(" "):
            raise ConfigError(f"{label} must be a named rclone remote (remote:path).")
        if folder not in ("", "/"):
            cls.relative_path(value=folder.removeprefix("/"), label=label)
        if folder.strip("/").split("/")[0].casefold() == HOLD_FOLDER:
            raise ConfigError(f"{label} is inside the reserved cleanup holding area.")
        return source
