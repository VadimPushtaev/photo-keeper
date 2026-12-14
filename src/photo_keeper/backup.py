"""Run ordered copy and organize steps and verify their cleanup conditions."""

import fcntl
import logging
import os
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

from photo_keeper.chain.run_result import RunResult
from photo_keeper.config import ChainConfig, StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.local.cleanup import LocalCleanup
from photo_keeper.local.file_scanner import LocalFileScanner
from photo_keeper.local.sorted_copy import SortedCopy
from photo_keeper.local.step_processor import LocalStepProcessor
from photo_keeper.locking import chain_lock
from photo_keeper.remote.cleanup import RemoteCleanup
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.remote.step_processor import RemoteStepProcessor
from photo_keeper.storage.local_storage import LocalStorage

logger = logging.getLogger(__name__)
BATCH_SIZE = 16


@contextmanager
def destination_lock(root: Path, *, shared: bool = False) -> Iterator[None]:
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


@dataclass
class ExecutedStep:
    step: StepConfig
    source: str | tuple[Layout, ...]
    client: Rclone
    remote_files: list[RemoteFile] | None = None
    local_copies: list[SortedCopy] | None = None

    def snapshot(self, *, dry_run: bool) -> list[RemoteFile]:
        if isinstance(self.source, str):
            if dry_run and self.remote_files is not None:
                return self.remote_files
            return self.client.list_files(source=self.source, recursive=self.step.recursive)
        return list(LocalFileScanner(layouts=self.source, recursive=self.step.recursive).snapshot())


def _clean_steps(runs: list[ExecutedStep], result: RunResult, *, dry_run: bool) -> None:
    preceding: list[ExecutedStep] = []
    for run in runs:
        if run.step.delete_source:
            before = result.failed
            upstream = [
                entry for earlier in preceding for entry in earlier.snapshot(dry_run=dry_run)
            ]
            if isinstance(run.source, str):
                entries = run.snapshot(dry_run=dry_run)
                cleanup = RemoteCleanup(client=run.client, step=run.step, batch_size=BATCH_SIZE)
                cleanup.run(
                    source=run.source,
                    entries=entries,
                    result=result,
                    dry_run=dry_run,
                    upstream=upstream,
                )
            elif run.local_copies:
                cleanup = LocalCleanup(client=run.client, upstream=upstream)
                deleted, planned, failed = cleanup.run(copies=run.local_copies, dry_run=dry_run)
                result.raw_deleted += deleted
                result.raw_delete_planned += planned
                result.failed += failed
            if result.failed > before:
                break
        preceding.append(run)


def run_chain(client: Rclone, chain: ChainConfig, *, dry_run: bool = False) -> RunResult:
    if not chain.enabled:
        raise KeeperError(f"Chain {chain.name!r} is disabled.")
    steps = chain.resolved_steps()
    if not steps:
        raise KeeperError("Chain requires at least one step with a source and destination.")

    result = RunResult()
    roots = {layout.root for step in steps for layout in step.outputs}
    roots.update(
        step.source.root for step in steps if step.delete_source and isinstance(step.source, Layout)
    )
    for root in roots:
        if not root.is_dir():
            raise KeeperError(f"Destination root must already exist: {root}")
        LocalStorage.check_path(root=Path(root.anchor), path=root)

    with ExitStack() as locks:
        if not dry_run:
            for root in sorted(roots):
                locks.enter_context(destination_lock(root, shared=True))
            locks.enter_context(chain_lock(chain.name, steps))

        runs = []
        previous: tuple[Layout, ...] = ()
        for number, step in enumerate(steps, start=1):
            logger.info(
                "Step %d/%d: %s to %s", number, len(steps), step.kind, step.destination.path
            )
            source = step.source
            if source == "previous":
                source = previous
            elif isinstance(source, Layout):
                source = (source,)

            step_client = client
            if step.requests_per_second is not None:
                step_client = client.with_request_limit(step.requests_per_second)
            run = ExecutedStep(step, source, step_client)
            if isinstance(source, str):
                processor = RemoteStepProcessor(
                    client=step_client, step=step, batch_size=BATCH_SIZE
                )
                run.remote_files = processor.run(source=source, result=result, dry_run=dry_run)
            else:
                processor = LocalStepProcessor(step=step)
                copies = processor.run(sources=source, dry_run=dry_run)
                run.local_copies = copies.copies
                result.failed += copies.failed
                if step.kind == "organize":
                    result.sorted += copies.sorted
                    result.sort_unchanged += copies.unchanged
                    result.sort_planned += copies.planned
                else:
                    result.copied += copies.sorted
                    result.unchanged += copies.unchanged
                    result.planned += copies.planned
            runs.append(run)
            previous = step.outputs

        _clean_steps(runs, result, dry_run=dry_run)
    return result
