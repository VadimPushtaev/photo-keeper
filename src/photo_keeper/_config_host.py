"""Preserve Python's TOML grammar, POSIX filename encoding and user database lookup."""

import json
import math
import tomllib
from datetime import date, datetime, time
from pathlib import Path

from photo_keeper.bindings.timestamps import host_time
from photo_keeper.json_value import JsonValue

type Toml = str | int | float | date | time | list[Toml] | dict[str, Toml]


def syntax(value: Toml) -> JsonValue:
    """Encode tables in source order and preserve the distinction between dates and strings."""
    if isinstance(value, dict):
        return {"items": [[key, syntax(item)] for key, item in value.items()]}
    if isinstance(value, list):
        return [syntax(item) for item in value]
    if isinstance(value, datetime):
        wall, (zone, offset) = host_time(value)
        return {"timestamp": [wall, [zone, offset]]}
    if isinstance(value, (date, time)) or (isinstance(value, float) and not math.isfinite(value)):
        return None
    return value


def read_document(raw: bytes) -> str:
    path = Path(raw.decode("utf-8", "surrogatepass"))
    try:
        with path.open("rb") as file:
            table: dict[str, Toml] = tomllib.load(file)
    except (OSError, ValueError) as error:
        return json.dumps(str(error).encode("utf-8", "backslashreplace").decode())
    return json.dumps(syntax(table))


def path_parts(raw: bytes) -> str:
    path = Path(raw.decode("utf-8", "surrogatepass"))
    pairs: list[tuple[list[int], list[int]]] = [
        (
            list(part.encode("utf-8", "surrogatepass")),
            list(part.casefold().encode("utf-8", "surrogatepass")),
        )
        for part in path.parts
    ]
    return json.dumps(pairs)


def expand_path(raw: bytes) -> bytes:
    path = Path(raw.decode("utf-8", "surrogatepass")).expanduser()
    return str(path).encode("utf-8", "surrogatepass")


def config_directory(raw: bytes) -> bytes:
    path = Path(raw.decode("utf-8", "surrogatepass")).resolve().parent
    return str(path).encode("utf-8", "surrogatepass")
