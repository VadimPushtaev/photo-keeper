from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeGuard

from photo_keeper._lean_runtime.exceptions import LeanPyCallbackError
from photo_keeper.bindings import conversions
from photo_keeper.bindings.layout_value import LayoutValue, discover_plan
from photo_keeper.bindings.library import library
from photo_keeper.errors import KeeperError

if TYPE_CHECKING:
    from pathlib import Path

    from photo_keeper._lean_runtime.library import ScanPlan
    from photo_keeper.json_value import JsonValue

__all__ = ["Layout"]
_MAX_OCTET = 0xFF


@dataclass(frozen=True)
class Layout(LayoutValue):
    def folder_paths(self) -> list[Path]:
        return [conversions.path(raw) for raw in library.archive_directories(self.discover())]

    def discover(self, previous: ScanPlan | None = None) -> ScanPlan:
        """Add the matching directories to an opaque Lean scan plan."""
        try:
            plan, error = discover_plan(self, previous)
        except LeanPyCallbackError as exc:
            # SIGINT can arrive as lean.py enters Python, before the filesystem callback runs.
            if exc.python_type == "KeyboardInterrupt":
                raise KeyboardInterrupt(exc.python_message) from exc
            raise
        if error is None:
            return plan
        if isinstance(error, BaseException):
            raise error
        raise self._folder_error(error)

    @classmethod
    def _folder_error(cls, error: str) -> Exception:
        payload: JsonValue = json.loads(error)
        if isinstance(payload, dict):
            os_error = payload.get("os")
            if isinstance(os_error, dict):
                number, path = os_error.get("number"), os_error.get("path")
                if isinstance(number, int) and cls._is_octets(path):
                    return OSError(number, os.strerror(number), str(conversions.path(path)))
            symlink = payload.get("symlink")
            if isinstance(symlink, dict) and cls._is_octets(path := symlink.get("path")):
                return KeeperError(f"Refusing destination symlink: {conversions.path(path)}")
        elif payload == "escape":
            return KeeperError("Destination path escapes the configured root.")
        elif payload == "baseMismatch":
            return ValueError("Layout path is not relative to its base")
        return RuntimeError(f"Unexpected Lean folder result: {payload!r}")

    @staticmethod
    def _is_octets(value: JsonValue) -> TypeGuard[list[int]]:
        return isinstance(value, list) and all(
            type(octet) is int and 0 <= octet <= _MAX_OCTET for octet in value
        )
