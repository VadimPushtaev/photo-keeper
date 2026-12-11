"""Python value types for the Lean folder layout."""

import errno
import json
import os
import re
import stat
from dataclasses import dataclass
from functools import cached_property
from operator import index
from pathlib import Path

from photo_keeper import _layout
from photo_keeper.errors import KeeperError

FIELDS = frozenset(json.loads(_layout.field_names()))


def _encode(name: str) -> list[int]:
    return list(name.encode("utf-8", "surrogatepass"))


def _path(octets: list[int]) -> Path:
    return Path(bytes(octets).decode("utf-8", "surrogatepass"))


def _file_kind(path: str) -> str:
    try:
        mode = os.lstat(path).st_mode
    except ValueError:
        # Match pathlib predicates for embedded NULs and unencodable names.
        return "other"
    except OSError as error:
        if error.errno in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
            return "other"
        raise
    if stat.S_ISDIR(mode):
        return "directory"
    return "symlink" if stat.S_ISLNK(mode) else "other"


def _directory_entries(path: str, pattern: str) -> str:
    matches = re.compile(pattern).fullmatch
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with os.scandir(fd) as entries:
            rows = []
            for entry in entries:
                if not matches(entry.name):
                    continue
                try:
                    if not entry.is_dir(follow_symlinks=False):
                        continue
                    error = None
                except OSError as exc:
                    # Lean propagates this lookup error only if the name matches.
                    if exc.errno is None:
                        raise
                    error = exc.errno
                rows.append((_encode(entry.name), error))
    except OSError as exc:
        # scandir on a descriptor can omit the directory name from its error.
        if exc.errno is not None and not isinstance(exc.filename, str):
            raise OSError(exc.errno, exc.strerror, path) from exc
        raise
    finally:
        os.close(fd)
    return json.dumps(rows)


@dataclass(frozen=True)
class Folder:
    path: Path
    year: int | None = None
    month: int | None = None


@dataclass(frozen=True)
class Layout:
    path: Path
    base: Path | None = None

    @cached_property
    def _native(self):
        components = [(_encode(p), _encode(p.casefold())) for p in self.path.parts]
        base = None if self.base is None else [_encode(p) for p in self.base.parts]
        return _layout.pk_make(json.dumps({"components": components, "base": base}))

    def __getstate__(self):
        state = super().__getstate__()
        # object.__getstate__ also returns slot values for subclasses that define slots.
        attrs = dict((state[0] if isinstance(state, tuple) else state) or {})
        attrs.pop("_native", None)
        return (attrs, state[1]) if isinstance(state, tuple) else attrs

    @property
    def fields(self) -> frozenset[str]:
        return frozenset(json.loads(_layout.pk_fields(self._native)))

    @property
    def root(self) -> Path:
        return Path(_layout.pk_root(self._native))

    def render(self, year: int, month: int) -> Path:
        return Path(_layout.pk_render(self._native, json.dumps((index(year), index(month)))))

    def overlaps(self, other: "Layout") -> bool:
        return _layout.pk_overlaps(self._native, other._native)

    def folders(self) -> list[Folder]:
        match json.loads(_layout.pk_folders(self._native, _file_kind, _directory_entries)):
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
