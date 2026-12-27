"""Operations on no-follow POSIX descriptors used by the Lean lock registry."""

import fcntl
import os
from typing import TextIO


def open_lock(path: str, create: bool, /) -> TextIO:  # noqa: FBT001
    flags = os.O_RDWR | os.O_NOFOLLOW
    if create:
        flags |= os.O_CREAT
    return os.fdopen(os.open(path, flags, 0o600), "r+", encoding="utf-8")


def acquire(handle: TextIO, exclusive: bool, wait: bool, /) -> bool:  # noqa: FBT001
    mode = fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH
    try:
        fcntl.flock(handle, mode if wait else mode | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True
