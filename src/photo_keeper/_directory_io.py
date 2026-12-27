"""One no-follow directory read with byte-preserving names and per-entry errno."""

import errno
import json
import os
import re


def lstat_mode(path: str) -> int:
    """Return mode zero for a missing or unrepresentable path, as pathlib predicates do."""
    try:
        return os.lstat(path).st_mode
    except ValueError:
        return 0
    except OSError as error:
        if error.errno in (errno.ENOENT, errno.ENOTDIR, errno.ELOOP):
            return 0
        raise


def scandir(path: bytes, pattern: str = "") -> str:
    accepts = re.compile(pattern).fullmatch if pattern else None
    name = path.decode("utf-8", "surrogatepass")
    directory = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        with os.scandir(directory) as entries:
            rows = []
            for entry in entries:
                if accepts is not None and not accepts(entry.name):
                    continue
                number = 0
                try:
                    if entry.is_dir(follow_symlinks=False):
                        kind = "directory"
                    elif entry.is_file(follow_symlinks=False):
                        kind = "file"
                    else:
                        kind = "other"
                except OSError as exc:
                    if exc.errno is None:
                        raise
                    kind, number = "other", exc.errno
                rows.append((entry.name.encode("utf-8", "surrogatepass").hex(), (kind, number)))
            return json.dumps(rows, separators=(",", ":"))
    except OSError as exc:
        # scandir on a descriptor can omit the directory from a read error.
        filename: object = exc.filename
        if exc.errno is not None and not isinstance(filename, str):
            raise OSError(exc.errno, exc.strerror, name) from exc
        raise
    finally:
        os.close(directory)
