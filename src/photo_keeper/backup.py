"""Run ordered copy and organize steps and verify their cleanup conditions."""

import fcntl
import logging
import os
import tempfile
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from datetime import UTC
from itertools import batched
from pathlib import Path

from photo_keeper.chain.upstream_files import UpstreamFiles
from photo_keeper.config import ChainConfig, StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.layout import Layout
from photo_keeper.local.cleanup import LocalCleanup
from photo_keeper.local.file_scanner import LocalFileScanner
from photo_keeper.local.sorted_copy import SortedCopy
from photo_keeper.local.step_processor import LocalStepProcessor
from photo_keeper.locking import chain_lock
from photo_keeper.media.media_reader import MediaReader
from photo_keeper.remote.rclone import Rclone
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage
from photo_keeper.storage.remote_checksum_storage import RemoteChecksumStorage

logger = logging.getLogger(__name__)
BATCH_SIZE = 16


@dataclass
class RunResult:
    copied: int = 0
    unchanged: int = 0
    planned: int = 0
    failed: int = 0
    sorted: int = 0
    sort_unchanged: int = 0
    sort_planned: int = 0
    source_deleted: int = 0
    raw_deleted: int = 0
    source_delete_planned: int = 0
    raw_delete_planned: int = 0


def _format_size(size: int) -> str:
    if size < 0:
        return "unknown size"
    if size < 1024:
        return f"{size} B"
    scaled = size / 1024
    for unit in ("KiB", "MiB", "GiB", "TiB", "PiB"):
        if scaled < 1024:
            return f"{scaled:.1f} {unit}"
        scaled /= 1024
    return f"{scaled:.1f} EiB"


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


def _target(step: StepConfig, entry: RemoteFile, path: Path) -> Path:
    output = step.destination
    if not output.fields:
        return output.path / entry.path
    year = month = None
    if step.date_source == "capture":
        if "{month}" in output.fields:
            captured = MediaReader.read(path).capture_date
            if captured is not None:
                year, month = captured.year, captured.month
        else:
            year = MediaReader.capture_year(path)
    if year is None:
        if entry.modified is None:
            raise KeeperError(f"No usable date for {entry.path}.")
        year, month = entry.modified.year, entry.modified.month
    return output.render(year, month or 1) / entry.path


class ArchiveLookup:
    """Cache each relevant archive directory's names for the planning pass."""

    def __init__(self, layout: Layout):
        self.root = layout.root
        self.folders = layout.folders()
        self._names: dict[Path, set[str]] = {}

    def contains(self, path: Path) -> bool:
        parent = path.parent
        if parent not in self._names:
            try:
                LocalStorage.check_path(root=self.root, path=parent)
                with os.scandir(parent) as entries:
                    names = {entry.name.casefold() for entry in entries}
            except (KeeperError, FileNotFoundError, NotADirectoryError):
                names = set()
            self._names[parent] = names
        # The final stat and hash use the actual path, so this also works on NTFS.
        return path.name.casefold() in self._names[parent]


def _find_existing(
    client: Rclone, root: Path, step: StepConfig, entry: RemoteFile, archive: ArchiveLookup
) -> Path | None:
    storage = RemoteChecksumStorage(client=client)
    publisher = FilePublisher(root=root, storage=storage)
    if entry.checksum is None or entry.size < 0:
        return None
    if step.date_source == "modified" or not step.destination.fields:
        target = _target(step, entry, root)
        target, unchanged = publisher.choose(
            target=target, size=entry.size, checksum=entry.checksum
        )
        return target if unchanged else None

    kind, digest = entry.checksum
    for folder in archive.folders:
        target = folder.path / entry.path
        for candidate in (target, publisher.alternate(target=target, digest=digest)):
            if not archive.contains(candidate):
                continue
            # Unrelated years can have an unrelated directory or symlink at this name.
            try:
                LocalStorage.check_path(root=root, path=candidate)
                size = LocalStorage.size(candidate)
            except (KeeperError, NotADirectoryError):
                continue
            if size == entry.size and storage.digest(path=candidate, kind=kind) == digest:
                if _target(step, entry, candidate) == target:
                    return candidate
    return None


def _publish_file(
    client: Rclone, root: Path, step: StepConfig, entry: RemoteFile, staged: Path
) -> tuple[Path, bool, int]:
    size = LocalStorage.size(staged)
    if size is None:
        raise KeeperError("rclone did not download the listed file.")
    if entry.size >= 0 and size != entry.size:
        raise KeeperError("Download failed size verification.")
    storage = RemoteChecksumStorage(client=client)
    publisher = FilePublisher(root=root, storage=storage)
    checksum = entry.checksum
    if checksum is None:
        checksum = ("sha256", storage.digest(path=staged, kind="sha256"))
    elif storage.digest(path=staged, kind=checksum[0]) != checksum[1]:
        raise KeeperError("Download failed checksum verification.")

    preferred = _target(step, entry, staged)
    target, unchanged = publisher.choose(target=preferred, size=size, checksum=checksum)
    if not unchanged:
        target.parent.mkdir(parents=True, exist_ok=True)
        LocalStorage.check_path(root=root, path=target)
        if entry.modified is not None:
            modified = entry.modified
            if modified.tzinfo is None:
                modified = modified.replace(tzinfo=UTC)
            os.utime(staged, (modified.timestamp(), modified.timestamp()))
        with staged.open("rb") as file:
            os.fsync(file.fileno())
        target, unchanged = publisher.publish(
            preferred=preferred, staged=staged, size=size, checksum=checksum
        )
    return target, unchanged, size


def _log_batch(entries: tuple[RemoteFile, ...], number: int, count: int) -> None:
    known = [entry for entry in entries if entry.size >= 0]
    file_count = f"{len(entries)} {'file' if len(entries) == 1 else 'files'}"
    if not known:
        logger.info("Downloading batch %d/%d (%s, size unknown).", number, count, file_count)
        return
    total = _format_size(sum(entry.size for entry in known))
    unknown = len(entries) - len(known)
    if unknown:
        total += f" listed, {unknown} with unknown size"
    largest = max(known, key=lambda entry: entry.size)
    logger.info(
        "Downloading batch %d/%d (%s, %s). Largest listed file is %s (%s).",
        number,
        count,
        file_count,
        total,
        largest.path,
        _format_size(largest.size),
    )


def _copy_batch(
    client: Rclone,
    root: Path,
    step: StepConfig,
    source: str,
    entries: tuple[RemoteFile, ...],
    result: RunResult,
) -> None:
    with tempfile.TemporaryDirectory(prefix=".photo-keeper-", dir=root) as folder:
        staging = Path(folder)
        batch_failed = False
        try:
            client.download_batch(source=source, entries=entries, target=staging)
        except KeeperError as exc:
            batch_failed = True
            logger.warning("rclone batch reported an error: %s", exc)

        logger.info("Verifying and filing the downloaded batch.")
        for entry in entries:
            try:
                # A failed transfer can leave a staged file behind. Match the listed
                # checksum before publishing from a failed batch.
                if batch_failed and entry.checksum is None:
                    raise KeeperError(
                        "Cannot verify this file after a failed batch without a remote checksum."
                    )
                staged = staging / entry.path
                LocalStorage.check_path(root=staging, path=staged)
                target, unchanged, size = _publish_file(client, root, step, entry, staged)
                if unchanged:
                    result.unchanged += 1
                    logger.info("Already verified: %s (%s)", target, _format_size(size))
                else:
                    result.copied += 1
                    logger.info("Copied %s (%s) to %s", entry.path, _format_size(size), target)
            except (KeeperError, OSError) as exc:
                result.failed += 1
                logger.error("Cannot copy %s: %s", entry.path, exc)


def _delete_source_batch(client: Rclone, source: str, paths: list[Path], result: RunResult) -> bool:
    logger.info("Deleting %d verified files from %s.", len(paths), source)
    try:
        client.delete_files(source=source, paths=paths)
    except (KeeperError, OSError) as exc:
        result.failed += 1
        logger.error("Source cleanup failed for %s: %s", source, exc)
        return False
    result.source_deleted += len(paths)
    logger.info("Deleted %d verified source files.", len(paths))
    return True


def _within_window(step: StepConfig, entries: list[RemoteFile]) -> list[RemoteFile]:
    window = step.window
    if window is None:
        return entries
    eligible = []
    missing = 0
    for entry in entries:
        if entry.modified is None:
            missing += 1
        elif window.includes(entry.modified):
            eligible.append(entry)
    logger.info(
        "Modification window [%s, %s): %d eligible, %d outside, %d without a modification time.",
        window.modified_from.isoformat(),
        window.modified_before.isoformat(),
        len(eligible),
        len(entries) - len(eligible) - missing,
        missing,
    )
    return eligible


def _clean_source(
    client: Rclone,
    root: Path,
    step: StepConfig,
    source: str,
    entries: list[RemoteFile],
    result: RunResult,
    *,
    dry_run: bool,
    upstream: list[RemoteFile],
) -> None:
    archive = ArchiveLookup(step.destination)
    earlier = UpstreamFiles(entries=upstream, storage=RemoteChecksumStorage(client=client))
    candidates: list[Path] = []
    for entry in _within_window(step, entries):
        try:
            raw = _find_existing(client, root, step, entry, archive)
            if raw is None:
                continue
            assert entry.checksum is not None  # A verified match requires a remote checksum.
            if earlier.contains(
                path=raw, relative=entry.path, size=entry.size, checksum=entry.checksum
            ):
                continue
            if dry_run:
                result.source_delete_planned += 1
                logger.info(
                    "Would delete source file %s after verifying its output %s", entry.path, raw
                )
            else:
                candidates.append(entry.path)
        except (KeeperError, OSError) as exc:
            result.failed += 1
            logger.error("Cannot verify output copy for source cleanup of %s: %s", entry.path, exc)
        if len(candidates) == BATCH_SIZE:
            if not _delete_source_batch(client, source, candidates, result):
                return
            candidates = []
    if candidates:
        _delete_source_batch(client, source, candidates, result)


def _copy_remote(
    client: Rclone, step: StepConfig, source: str, result: RunResult, *, dry_run: bool
) -> list[RemoteFile]:
    root = step.destination.root
    archive = ArchiveLookup(step.destination)
    pending = []
    upstream = client.list_files(source=source, recursive=step.recursive)
    # Keep the full listing for presence checks by downstream cleanup.
    for entry in _within_window(step, upstream):
        try:
            existing = _find_existing(client, root, step, entry, archive)
            if existing is not None:
                result.unchanged += 1
                logger.info("Already verified: %s (%s)", existing, _format_size(entry.size))
            elif dry_run:
                if step.date_source == "capture" and step.destination.fields:
                    precision = "date" if "{month}" in step.destination.fields else "year"
                    logger.info(
                        "Would download %s (%s) to check its capture %s.",
                        entry.path,
                        _format_size(entry.size),
                        precision,
                    )
                else:
                    target = _target(step, entry, root)
                    logger.info(
                        "Would check and copy %s (%s) into %s",
                        entry.path,
                        _format_size(entry.size),
                        target.parent,
                    )
                result.planned += 1
            else:
                pending.append(entry)
        except (KeeperError, OSError) as exc:
            result.failed += 1
            logger.error("Cannot copy %s: %s", entry.path, exc)

    batch_count = (len(pending) + BATCH_SIZE - 1) // BATCH_SIZE
    for number, batch in enumerate(batched(pending, BATCH_SIZE), start=1):
        _log_batch(batch, number, batch_count)
        _copy_batch(client, root, step, source, batch, result)
    return upstream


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
                _clean_source(
                    run.client,
                    run.step.destination.root,
                    run.step,
                    run.source,
                    entries,
                    result,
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
                run.remote_files = _copy_remote(step_client, step, source, result, dry_run=dry_run)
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
