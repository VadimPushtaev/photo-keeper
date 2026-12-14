"""Python value types for the Lean folder layout."""

import json
import os
from dataclasses import dataclass

from photo_keeper._lean_runtime.exceptions import LeanPyCallbackError
from photo_keeper.errors import KeeperError
from photo_keeper.layout import conversions
from photo_keeper.layout.binding import library
from photo_keeper.layout.folder import Folder


@dataclass(frozen=True)
class Layout(
    library.value_class(
        "make_layout",
        prepare=conversions.layout_args,
        properties=("root", "fields"),
        inputs={"year": conversions.decimal, "month": conversions.decimal},
        results={
            "root": conversions.path,
            "render": conversions.path,
            "fields": frozenset,
            "overlaps": bool,
        },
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
                raise OSError(number, os.strerror(number), str(conversions.path(path)))
            case {"symlink": {"path": path}}:
                raise KeeperError(f"Refusing destination symlink: {conversions.path(path)}")
            case "escape":
                raise KeeperError("Destination path escapes the configured root.")
            case "baseMismatch":
                raise ValueError("Layout path is not relative to its base")
            case other:
                raise RuntimeError(f"Unexpected Lean folder result: {other!r}")
