"""Python value types for the Lean folder layout."""

import json
import os
from dataclasses import dataclass
from operator import index
from pathlib import Path

from photo_keeper._lean_runtime.exceptions import LeanPyCallbackError
from photo_keeper._lean_runtime.library import LeanLibrary
from photo_keeper.errors import KeeperError

_lib = LeanLibrary(Path(__file__).with_name("_lean_runtime") / "libPhotoKeeper.so", "PhotoKeeper")
FIELDS = frozenset(_lib.field_names(None))


def _encode(name: str) -> bytes:
    return name.encode("utf-8", "surrogatepass")


def _path(octets: bytes | list[int]) -> Path:
    return Path(bytes(octets).decode("utf-8", "surrogatepass"))


def _layout_args(path: Path, base: Path | None = None):
    components = [(_encode(p), _encode(p.casefold())) for p in path.parts]
    return components, None if base is None else [_encode(p) for p in base.parts]


def _decimal(value: int) -> str:
    return str(index(value))


def _folder_path(name) -> Path:
    return _path(_lib.path_bytes(name))


Folder = _lib.record_class("PhotoKeeper.Layout.Folder", decode={"path": _folder_path})


@dataclass(frozen=True)
class Layout(
    _lib.value_class(
        "make_layout",
        prepare=_layout_args,
        properties=("root", "fields"),
        inputs={"year": _decimal, "month": _decimal},
        results={"root": _path, "render": _path, "fields": frozenset, "overlaps": bool},
    )
):
    def folders(self) -> list[Folder]:
        try:
            rows, error = super().folders()
        except LeanPyCallbackError as exc:
            # SIGINT can arrive as lean.py enters Python, before the filesystem callback runs.
            if exc.python_type == "KeyboardInterrupt":
                raise KeyboardInterrupt(exc.python_message) from exc
            raise
        if error is None:
            return rows
        if isinstance(error, BaseException):
            raise error
        match json.loads(error):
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
