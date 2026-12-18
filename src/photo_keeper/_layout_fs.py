"""Filesystem primitives called from Lean through lean.py."""

import errno
import json
import os
import re
import stat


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


def _directory_entries(*, path: str, pattern: str) -> str:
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
                rows.append((entry.name, error))
    except OSError as exc:
        # scandir on a descriptor can omit the directory name from its error.
        filename: object = exc.filename
        if exc.errno is not None and not isinstance(filename, str):
            raise OSError(exc.errno, exc.strerror, path) from exc
        raise
    finally:
        os.close(fd)
    return json.dumps(rows)


def query(encoded_path: bytes, pattern: str) -> str | BaseException:
    try:
        path = encoded_path.decode("utf-8", "surrogatepass")
        return _directory_entries(path=path, pattern=pattern) if pattern else _file_kind(path)
    except BaseException as error:  # noqa: BLE001
        # lean.py translates Python exceptions into strings. Return the object to re-raise it.
        return error
