"""Coordinate chain runs that use the same folders or rclone sources."""

import fcntl
import json
import os
import tempfile
from collections.abc import Iterator, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, TextIO

from photo_keeper.config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout

_RECORD_PREFIX = ".photo-keeper-run-"


@dataclass(frozen=True)
class PathAccess:
    path: Path  # An absolute local path or a relative rclone remote and folder.
    mode: Literal["read", "publish", "delete"]

    def conflicts(self, other: "PathAccess") -> bool:
        if self.mode == other.mode and self.mode != "delete":
            return False
        if self.path.is_absolute() != other.path.is_absolute():
            return False
        if self.path.is_absolute():
            return Layout(self.path).overlaps(Layout(other.path))
        left = Path(str(self.path).casefold())
        right = Path(str(other.path).casefold())
        return left.is_relative_to(right) or right.is_relative_to(left)


def _accesses(steps: Sequence[StepConfig]) -> Iterator[PathAccess]:
    previous: tuple[Layout, ...] = ()
    for step in steps:
        for output in step.outputs:
            yield PathAccess(output.path, "publish")
        mode = "delete" if step.delete_source else "read"
        if isinstance(step.source, Layout):
            yield PathAccess(step.source.path, mode)
        elif step.source == "previous":
            for layout in previous:
                yield PathAccess(layout.path, mode)
        else:
            name, _, folder = step.source.partition(":")
            yield PathAccess(Path(f"{name}:") / folder.lstrip("/"), mode)
        previous = step.outputs


def _lock_directory() -> Path:
    # Terminal and cron runs use the same location in the user's home directory.
    return Path.home() / ".local/state/photo-keeper/locks"


def _open_lock(path: Path, *, create: bool = False) -> TextIO:
    flags = os.O_RDWR | os.O_NOFOLLOW
    if create:
        flags |= os.O_CREAT
    return os.fdopen(os.open(path, flags, 0o600), "r+", encoding="utf-8")


def _active_runs(directory: Path) -> Iterator[tuple[str, list[PathAccess]]]:
    for path in directory.glob(f"{_RECORD_PREFIX}*"):
        try:
            lock = _open_lock(path)
        except FileNotFoundError:
            continue  # The run finished while we were opening its record.
        with lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                name, entries = json.load(lock)
                # A write from an older process needs exclusive access.
                legacy_modes = {False: "read", True: "delete"}
                yield (
                    name,
                    [
                        PathAccess(Path(path), legacy_modes.get(mode, mode))
                        for path, mode in entries
                    ],
                )
            else:
                # This process exited before removing its record.
                path.unlink(missing_ok=True)


@contextmanager
def chain_lock(name: str, steps: Sequence[StepConfig]) -> Iterator[None]:
    directory = _lock_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    accesses = tuple(_accesses(steps))
    with ExitStack() as run:
        with _open_lock(directory / ".photo-keeper.lock", create=True) as registry:
            fcntl.flock(registry, fcntl.LOCK_EX)
            for active, active_accesses in _active_runs(directory):
                if name == active:
                    raise KeeperError(f"Chain {name!r} is already running.")
                for access in accesses:
                    if any(access.conflicts(other) for other in active_accesses):
                        raise KeeperError(
                            f"Chain {active!r} is using an overlapping path: {access.path}"
                        )
            record = run.enter_context(
                tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=directory, prefix=_RECORD_PREFIX, delete=False
                )
            )
            run.callback(Path(record.name).unlink, missing_ok=True)
            fcntl.flock(record, fcntl.LOCK_EX)
            json.dump([name, [(str(access.path), access.mode) for access in accesses]], record)
            record.flush()
        yield
