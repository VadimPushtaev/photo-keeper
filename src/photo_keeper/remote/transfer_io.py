import logging
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from photo_keeper.bindings.conversions import path as decode_path
from photo_keeper.chain.run_result import RunResult
from photo_keeper.config.step_config import StepConfig
from photo_keeper.remote.archive_io import ArchiveIO
from photo_keeper.remote.rclone import Rclone
from photo_keeper.storage.local_storage import LocalStorage

logger = logging.getLogger(__name__)


_BINARY_UNIT = 1024


class TransferIO(ArchiveIO):
    def __init__(
        self, *, client: Rclone, step: StepConfig, source: str, result: RunResult, stack: ExitStack
    ) -> None:
        super().__init__(client=client, step=step)
        self.client = client
        self.step = step
        self.source = source
        self.result = result
        self.batch = stack.enter_context(ExitStack())
        self.staging = self.root

    def begin_batch(self, names: list[bytes], sizes: list[str], number: int, count: int, /) -> None:
        known = [(n, int(s)) for n, s in zip(names, sizes, strict=True) if int(s) >= 0]
        files = f"{len(names)} {'file' if len(names) == 1 else 'files'}"
        if known:
            total = self._format_size(sum(s for _, s in known))
            if missing := len(names) - len(known):
                total += f" listed, {missing} with unknown size"

            def listed_size(member: tuple[bytes, int]) -> int:
                return member[1]

            largest, size = max(known, key=listed_size)
            logger.info(
                "Downloading batch %d/%d (%s, %s). Largest listed file is %s (%s).",
                number,
                count,
                files,
                total,
                decode_path(largest),
                self._format_size(size),
            )
        else:
            logger.info("Downloading batch %d/%d (%s, size unknown).", number, count, files)
        self.staging = Path(
            self.batch.enter_context(TemporaryDirectory(prefix=".photo-keeper-", dir=self.root))
        )

    def end_batch(self) -> None:
        self.batch.close()

    def staged(self, name: bytes) -> Path:
        file = self.staging / decode_path(name)
        LocalStorage.check_path(root=self.staging, path=file)
        return file

    def download(self, names: list[bytes]) -> None:
        self.client.download_batch(
            source=self.source, paths=[decode_path(n) for n in names], target=self.staging
        )

        logger.info("Verifying and filing the downloaded batch.")

    @staticmethod
    def batch_error(error: Exception) -> None:
        logger.warning("rclone batch reported an error: %s", error)
        logger.info("Verifying and filing the downloaded batch.")

    def copied(self, name: bytes, path: Path, size: str, /) -> None:
        self.result.copied += 1
        logger.info("Copied %s (%s) to %s", decode_path(name), self._format_size(int(size)), path)

    def unchanged(self, path: Path, size: str, /) -> None:
        self.result.unchanged += 1
        logger.info("Already verified: %s (%s)", path, self._format_size(int(size)))

    def copy_error(self, name: bytes, error: object, /) -> None:
        self.result.failed += 1
        logger.error("Cannot copy %s: %s", decode_path(name), error)

    def preview_copy(self, name: bytes, size: str, path: Path, /) -> None:
        self.result.planned += 1
        logger.info(
            "Would check and copy %s (%s) into %s",
            decode_path(name),
            self._format_size(int(size)),
            path.parent,
        )

    def preview_capture(self, name: bytes, size: str, precision: str, /) -> None:
        self.result.planned += 1
        logger.info(
            "Would download %s (%s) to check its capture %s.",
            decode_path(name),
            self._format_size(int(size)),
            precision,
        )

    def window(self, kept: int, outside: int, missing: int, /) -> None:
        if self.step.window is None:
            raise ValueError("Missing window bounds")
        start, stop = self.step.window
        logger.info(
            "Modification window [%s, %s): %d eligible, %d outside, "
            "%d without a modification time.",
            start.isoformat(),
            stop.isoformat(),
            kept,
            outside,
            missing,
        )

    def delete(self, names: list[bytes]) -> None:
        paths = [decode_path(n) for n in names]
        logger.info("Deleting %d verified files from %s.", len(paths), self.source)
        self.client.delete_files(source=self.source, paths=paths)
        self.result.source_deleted += len(paths)
        logger.info("Deleted %d verified source files.", len(paths))

    def preview_delete(self, name: bytes, path: Path, /) -> None:
        self.result.source_delete_planned += 1
        logger.info(
            "Would delete source file %s after verifying its output %s", decode_path(name), path
        )

    def verify_error(self, name: bytes, error: object, /) -> None:
        self.result.failed += 1
        logger.error(
            "Cannot verify output copy for source cleanup of %s: %s", decode_path(name), error
        )

    def delete_error(self, error: object) -> None:
        self.result.failed += 1
        logger.error("Source cleanup failed for %s: %s", self.source, error)

    @staticmethod
    def _format_size(size: int) -> str:
        if size < 0:
            return "unknown size"
        if size < _BINARY_UNIT:
            return f"{size} B"
        scaled = size / _BINARY_UNIT
        for unit in ("KiB", "MiB", "GiB", "TiB", "PiB"):
            if scaled < _BINARY_UNIT:
                return f"{scaled:.1f} {unit}"
            scaled /= _BINARY_UNIT
        return f"{scaled:.1f} EiB"
