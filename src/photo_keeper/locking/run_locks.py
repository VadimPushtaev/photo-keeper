import fcntl
import json
import os
import tempfile
from collections.abc import Iterator, Sequence
from contextlib import ExitStack, contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TextIO

from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.locking.path_access import AccessMode, PathAccess

if TYPE_CHECKING:
    from photo_keeper.json_value import JsonValue

_PAIR_LENGTH = 2  # Both the lock record and each access entry are serialized pairs.
_RECORD_PREFIX = ".photo-keeper-run-"


class RunLocks:
    def __init__(self, *, directory: Path) -> None:
        self.directory = directory

    @classmethod
    def for_user(cls) -> "RunLocks":
        return cls(directory=Path.home() / ".local/state/photo-keeper/locks")

    @staticmethod
    @contextmanager
    def destination(*, root: Path, shared: bool = False) -> Iterator[None]:
        """Coordinate with releases that hold an exclusive lock on the archive root."""
        fd = os.open(root / ".photo-keeper.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as lock:
            try:
                operation = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
                fcntl.flock(lock, operation | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise KeeperError(f"Another copy run is using {root}.") from exc
            try:
                yield
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)

    @contextmanager
    def chain(self, *, name: str, steps: Sequence[StepConfig]) -> Iterator[None]:
        directory = self.directory
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        accesses = tuple(self._accesses(steps))
        with ExitStack() as run:
            with self._open_lock(path=directory / ".photo-keeper.lock", create=True) as registry:
                fcntl.flock(registry, fcntl.LOCK_EX)
                for active, active_accesses in self._active_runs():
                    if name == active:
                        raise KeeperError(f"Chain {name!r} is already running.")
                    for access in accesses:
                        if any(access.conflicts(other) for other in active_accesses):
                            raise KeeperError(
                                f"Chain {active!r} is using an overlapping path: {access.path}"
                            )
                record = run.enter_context(
                    tempfile.NamedTemporaryFile(
                        mode="w",
                        encoding="utf-8",
                        dir=directory,
                        prefix=_RECORD_PREFIX,
                        delete=False,
                    )
                )
                run.callback(Path(record.name).unlink, missing_ok=True)
                fcntl.flock(record, fcntl.LOCK_EX)
                entries = [(str(access.path), access.mode) for access in accesses]
                json.dump((name, entries), record)
                record.flush()
            yield

    @staticmethod
    def _accesses(steps: Sequence[StepConfig]) -> Iterator[PathAccess]:
        previous: tuple[Layout, ...] = ()
        for step in steps:
            for output in step.outputs:
                yield PathAccess(path=output.path, mode="publish")
            mode: Literal["delete", "read"] = "delete" if step.delete_source else "read"
            if isinstance(step.source, Layout):
                yield PathAccess(path=step.source.path, mode=mode)
            elif step.source == "previous":
                for layout in previous:
                    yield PathAccess(path=layout.path, mode=mode)
            else:
                name, _, folder = step.source.partition(":")
                yield PathAccess(path=Path(f"{name}:") / folder.lstrip("/"), mode=mode)
            previous = step.outputs

    def _active_runs(self) -> Iterator[tuple[str, list[PathAccess]]]:
        for path in self.directory.glob(f"{_RECORD_PREFIX}*"):
            try:
                lock = self._open_lock(path=path)
            except FileNotFoundError:
                continue  # The run finished while we were opening its record.
            with lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    yield self._read_record(lock)
                else:
                    # This process exited before removing its record.
                    path.unlink(missing_ok=True)

    @staticmethod
    def _read_record(lock: TextIO) -> tuple[str, list[PathAccess]]:
        try:
            record: JsonValue = json.load(lock)
        except ValueError as exc:
            raise KeeperError("Invalid active lock record.") from exc
        if not isinstance(record, list) or len(record) != _PAIR_LENGTH:
            raise KeeperError("Invalid active lock record.")
        name, entries = record
        if not isinstance(name, str) or not isinstance(entries, list):
            raise KeeperError("Invalid active lock record.")
        accesses = []
        for entry in entries:
            if (
                not isinstance(entry, list)
                or len(entry) != _PAIR_LENGTH
                or not isinstance(entry[0], str)
            ):
                raise KeeperError("Invalid path in active lock record.")
            mode: AccessMode
            match entry[1]:
                case True:  # Older records marked exclusive write access with a boolean.
                    mode = "delete"
                case False:
                    mode = "read"
                case "read" | "publish" | "delete" as current:
                    mode = current
                case _:
                    raise KeeperError("Unknown access mode in active lock record.")
            accesses.append(PathAccess(path=Path(entry[0]), mode=mode))
        return name, accesses

    @staticmethod
    def _open_lock(*, path: Path, create: bool = False) -> TextIO:
        flags = os.O_RDWR | os.O_NOFOLLOW
        if create:
            flags |= os.O_CREAT
        return os.fdopen(os.open(path, flags, 0o600), "r+", encoding="utf-8")
