"""Preserve Python's TOML grammar, TOML value types and source order."""

import json
import math
import tomllib
from datetime import date, datetime, time, timedelta
from pathlib import Path

from photo_keeper.json_value import JsonValue

type Toml = str | int | float | date | time | list[Toml] | dict[str, Toml]


def syntax(value: Toml) -> JsonValue:
    """Encode tables in source order and preserve the distinction between dates and strings."""
    if isinstance(value, dict):
        return {"items": [[key, syntax(item)] for key, item in value.items()]}
    if isinstance(value, list):
        return [syntax(item) for item in value]
    if isinstance(value, datetime):
        tick = timedelta(microseconds=1)
        wall = (
            timedelta(
                days=value.toordinal(),
                hours=value.hour,
                minutes=value.minute,
                seconds=value.second,
                microseconds=value.microsecond,
            )
            // tick
        )
        delta = value.utcoffset()
        offset = None if delta is None else delta // tick
        zone = 0 if offset is None else offset + timedelta(days=1) // tick + 2
        return {"timestamp": [wall, [zone, offset]]}
    if isinstance(value, (date, time)) or (isinstance(value, float) and not math.isfinite(value)):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return {"number": str(value)}
    return value


def read_document(raw: bytes) -> str:
    path = Path(raw.decode("utf-8", "surrogatepass"))
    try:
        with path.open("rb") as file:
            table: dict[str, Toml] = tomllib.load(file)
    except (OSError, ValueError) as error:
        return json.dumps(str(error).encode("utf-8", "backslashreplace").decode())
    return json.dumps(syntax(table))
