from datetime import datetime

from photo_keeper.bindings.conversions import encode
from photo_keeper.bindings.listings import listing_stamp
from photo_keeper.json_value import JsonValue


def candidate(item: JsonValue) -> dict[str, JsonValue] | None:
    """Encode raw components with the host's Unicode case fold and ISO timestamp."""
    if not isinstance(item, dict):
        return None
    name = item.get("Path")
    size = item.get("Size")
    timestamp = item.get("ModTime")
    stamp = None
    valid = True
    if isinstance(timestamp, str) and timestamp:
        try:
            stamp = listing_stamp(datetime.fromisoformat(timestamp))
        except ValueError:
            valid = False
    elif timestamp:
        valid = False
    hashes = item.get("Hashes") or {}
    pairs: list[JsonValue] | None = None
    if isinstance(hashes, dict):
        pairs = [
            [key, value]
            for key, value in hashes.items()
            if key.isascii() and isinstance(value, str) and value.isascii()
        ]
    return {
        "label": repr(name),
        "path": list(encode(name)) if isinstance(name, str) else None,
        "folded": encode(name.casefold()).hex() if isinstance(name, str) else "",
        "firstFold": list(encode(name.partition("/")[0].casefold()))
        if isinstance(name, str)
        else [],
        "size": size if type(size) is int else None,
        "modified": stamp,
        "timeValid": valid,
        "hashes": pairs,
    }
