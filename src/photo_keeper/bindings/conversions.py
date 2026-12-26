import json
from operator import index
from pathlib import Path


def encode(name: str) -> bytes:
    return name.encode("utf-8", "surrogatepass")


def path(octets: bytes | list[int]) -> Path:
    return Path(bytes(octets).decode("utf-8", "surrogatepass"))


def decimal(value: int) -> str:
    return str(index(value))


def directory_parts(path: Path) -> str:
    """Send all path components in a single native string argument."""
    components: list[list[int]] = [list(encode(part)) for part in path.parts]
    return json.dumps(components)


def path_parts(path: Path) -> list[tuple[bytes, bytes]]:
    return [(encode(p), encode(p.casefold())) for p in path.parts]


def layout_args(
    path: Path, base: Path | None = None
) -> tuple[list[tuple[bytes, bytes]], list[bytes] | None]:
    return path_parts(path), None if base is None else [encode(p) for p in base.parts]
