import json
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from photo_keeper.bindings.library import library
from photo_keeper.bindings.timestamps import host_time
from photo_keeper.json_value import JsonValue

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing


def folded_name(path: Path) -> str:
    return path.as_posix().casefold().encode("utf-8", "surrogatepass").hex()


def listing_row(
    *, path: Path, size: int, modified: datetime | None, checksum: tuple[str, str] | None
) -> dict[str, JsonValue]:
    stamp: dict[str, JsonValue] | None = None
    if modified is not None:
        wall, (zone, offset) = host_time(modified)
        stamp = {
            "time": [wall, [zone, offset]],
            "year": modified.year,
            "month": modified.month,
            "iso": modified.isoformat(),
        }
    return {
        "path": list(path.as_posix().encode("utf-8", "surrogatepass")),
        "folded": folded_name(path),
        "size": size,
        "modified": stamp,
        "checksum": list(checksum) if checksum else None,
    }


def snapshot(rows: Iterable[dict[str, JsonValue]]) -> "Listing":
    batch: list[dict[str, JsonValue]] = list(rows)
    return library.remote_listing(json.dumps(batch))
