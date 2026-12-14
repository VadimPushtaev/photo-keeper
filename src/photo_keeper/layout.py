import json
import os
from dataclasses import dataclass
from typing import TypeGuard

from photo_keeper._lean_runtime.exceptions import LeanPyCallbackError
from photo_keeper.bindings import conversions
from photo_keeper.bindings.folder import Folder as Folder
from photo_keeper.bindings.layout_value import LayoutValue, folder_rows
from photo_keeper.errors import KeeperError
from photo_keeper.json_value import JsonValue


@dataclass(frozen=True)
class Layout(LayoutValue):
    def folders(self) -> list[Folder]:
        try:
            rows, error = folder_rows(self)
        except LeanPyCallbackError as exc:
            # SIGINT can arrive as lean.py enters Python, before the filesystem callback runs.
            if exc.python_type == "KeyboardInterrupt":
                raise KeyboardInterrupt(exc.python_message) from exc
            raise
        if error is None:
            return rows
        if isinstance(error, BaseException):
            raise error
        payload: JsonValue = json.loads(error)
        if isinstance(payload, dict):
            os_error = payload.get("os")
            if isinstance(os_error, dict):
                number, path = os_error.get("number"), os_error.get("path")
                if isinstance(number, int) and self._is_octets(path):
                    raise OSError(number, os.strerror(number), str(conversions.path(path)))
            symlink = payload.get("symlink")
            if isinstance(symlink, dict) and self._is_octets(path := symlink.get("path")):
                raise KeeperError(f"Refusing destination symlink: {conversions.path(path)}")
        elif payload == "escape":
            raise KeeperError("Destination path escapes the configured root.")
        elif payload == "baseMismatch":
            raise ValueError("Layout path is not relative to its base")
        raise RuntimeError(f"Unexpected Lean folder result: {payload!r}")

    @staticmethod
    def _is_octets(value: JsonValue) -> TypeGuard[list[int]]:
        return isinstance(value, list) and all(
            type(octet) is int and 0 <= octet <= 255 for octet in value
        )
