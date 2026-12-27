import json
from collections.abc import Iterable
from datetime import datetime
from itertools import batched
from pathlib import Path
from typing import TYPE_CHECKING

from photo_keeper.bindings.library import library
from photo_keeper.bindings.timestamps import host_time
from photo_keeper.json_value import JsonValue

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing


def folded_name(path: Path) -> str:
    return path.as_posix().casefold().encode("utf-8", "surrogatepass").hex()


def listing_stamp(modified: datetime | None) -> dict[str, JsonValue] | None:
    if modified is None:
        return None
    wall, (zone, offset) = host_time(modified)
    return {
        "time": [wall, [zone, offset]],
        "year": modified.year,
        "month": modified.month,
        "iso": modified.isoformat(),
    }


def listing_row(
    *, path: Path, size: int, modified: datetime | None, checksum: tuple[str, str] | None
) -> dict[str, JsonValue]:
    return {
        "path": list(path.as_posix().encode("utf-8", "surrogatepass")),
        "folded": folded_name(path),
        "size": size,
        "modified": listing_stamp(modified),
        "checksum": list(checksum) if checksum else None,
    }


def encoded_chunks(rows: Iterable[dict[str, JsonValue] | None]) -> list[str]:
    return [json.dumps(chunk) for chunk in batched(rows, 256)]


def snapshot(rows: Iterable[dict[str, JsonValue]]) -> "Listing":
    return library.remote_listing(encoded_chunks(rows))
