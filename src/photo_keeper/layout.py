"""Python value types for the Lean folder layout."""

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from operator import index
from pathlib import Path
from threading import get_ident, local

from photo_keeper._lean_runtime.exceptions import LeanPyCallbackError
from photo_keeper._lean_runtime.library import LeanLibrary
from photo_keeper.errors import KeeperError

_lib = LeanLibrary(Path(__file__).with_name("_lean_runtime") / "libPhotoKeeper.so", "PhotoKeeper")
FIELDS = frozenset(_lib.field_names(None))


def _encode(name: str) -> bytes:
    return name.encode("utf-8", "surrogatepass")


def _path(octets: bytes | list[int]) -> Path:
    return Path(bytes(octets).decode("utf-8", "surrogatepass"))


def _make_layout(path: Path, base: Path | None):
    components = [(_encode(p), _encode(p.casefold())) for p in path.parts]
    base_parts = None if base is None else [_encode(p) for p in base.parts]
    return _lib.make_layout(_lib.LayoutInput(components, base_parts))


class _ThreadLayouts:
    def __init__(self):
        self.owner = get_ident()
        _lib.ffi.lib.lean_initialize_thread()
        self.get = lru_cache(maxsize=32)(_make_layout)
        self.finalize = _lib.ffi.lib.lean_finalize_thread

    def __del__(self):
        self.get.cache_clear()
        if self.owner == get_ident():
            self.finalize()


_layouts = local()


@dataclass(frozen=True)
class Folder:
    path: Path
    year: int | None = None
    month: int | None = None


@dataclass(frozen=True)
class Layout:
    path: Path
    base: Path | None = None

    @property
    def _native(self):
        if not hasattr(_layouts, "cache"):
            _layouts.cache = _ThreadLayouts()
        return _layouts.cache.get(self.path, self.base)

    @property
    def fields(self) -> frozenset[str]:
        return frozenset(_lib.layout_fields(self._native))

    @property
    def root(self) -> Path:
        return _path(_lib.layout_root(self._native))

    def render(self, year: int, month: int) -> Path:
        return _path(_lib.layout_render(self._native, str(index(year)), str(index(month))))

    def overlaps(self, other: "Layout") -> bool:
        return bool(_lib.layout_overlaps(self._native, other._native))

    def folders(self) -> list[Folder]:
        try:
            reply = _lib.layout_folders(self._native)
        except LeanPyCallbackError as error:
            # SIGINT can arrive as lean.py enters Python, before the filesystem callback runs.
            if error.python_type == "KeyboardInterrupt":
                raise KeyboardInterrupt(error.python_message) from error
            raise
        if isinstance(reply, BaseException):
            raise reply
        match json.loads(reply):
            case list() as rows:
                return [Folder(_path(row["path"]), **row["dates"]) for row in rows]
            case {"os": {"number": number, "path": path}}:
                raise OSError(number, os.strerror(number), str(_path(path)))
            case {"symlink": {"path": path}}:
                raise KeeperError(f"Refusing destination symlink: {_path(path)}")
            case "escape":
                raise KeeperError("Destination path escapes the configured root.")
            case "baseMismatch":
                raise ValueError("Layout path is not relative to its base")
            case other:
                raise RuntimeError(f"Unexpected Lean folder result: {other!r}")
