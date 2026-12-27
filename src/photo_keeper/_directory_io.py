"""One no-follow directory read with byte-preserving names and per-entry errno."""

import json
import os


def scandir(path: bytes) -> str:
    directory = os.open(
        path.decode("utf-8", "surrogatepass"), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    )
    try:
        with os.scandir(directory) as entries:
            rows = []
            for entry in entries:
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
    finally:
        os.close(directory)
