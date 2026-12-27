import hashlib
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, Unpack, override

from photo_keeper.errors import KeeperError
from photo_keeper.remote.rclone import Rclone
from tests.listed_file import RemoteFile
from tests.listing_helpers import listing

if TYPE_CHECKING:
    from photo_keeper._lean_runtime.library import Listing


class FileMetadata(TypedDict, total=False):
    size: int
    modified: datetime | None
    checksum: tuple[str, str] | None


class FakeRclone(Rclone):
    def __init__(self) -> None:
        super().__init__()
        self.entries: list[RemoteFile] = []
        self.payloads: dict[Path, bytes | BaseException] = {}
        self.downloads: list[tuple[str, Path]] = []
        self.batches: list[tuple[Path, ...]] = []
        self.list_calls: list[tuple[str, bool]] = []
        self.removed: list[Path] = []

    @override
    def with_request_limit(self, requests_per_second: float) -> Rclone:
        raise AssertionError("Supply the scoped fake client in tests that set a request limit")

    @override
    def _run(
        self, *arguments: str, inherit_output: bool = False, input_text: str | None = None
    ) -> str:
        raise AssertionError(f"Unexpected rclone command in test: {arguments}")

    def add(
        self,
        *,
        path: str | Path = "photo.jpg",
        data: bytes = b"photo contents",
        **overrides: Unpack[FileMetadata],
    ) -> RemoteFile:
        path = Path(path)
        self.entries.append(
            RemoteFile(
                path=path,
                size=overrides.get("size", len(data)),
                modified=overrides.get("modified", datetime(2025, 6, 15, 12, tzinfo=UTC)),
                checksum=overrides.get("checksum", ("sha256", hashlib.sha256(data).hexdigest())),
            )
        )
        self.payloads[path] = data
        return self.entries[-1]

    @override
    def list_files(self, *, source: str, recursive: bool) -> "Listing":
        self.list_calls.append((source, recursive))
        return listing(*self.entries)

    @override
    def delete_files(self, *, source: str, paths: Sequence[Path]) -> None:
        self.removed.extend(paths)
        self.entries = [entry for entry in self.entries if entry.path not in paths]

    @override
    def download_batch(self, *, source: str, paths: Sequence[Path], target: Path) -> None:
        self.batches.append(tuple(paths))
        failed = False
        for path in paths:
            self.downloads.append((source, path))
            data = self.payloads[path]
            staged = target / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, BaseException):
                staged.write_bytes(b"partial")
                if isinstance(data, KeyboardInterrupt):
                    raise data
                failed = True
            else:
                staged.write_bytes(data)
        if failed:
            raise KeeperError("rclone copy failed")

    @override
    def hashsum(self, *, kind: str, path: Path) -> str:
        if kind == "mailru":
            data = path.read_bytes()
            if len(data) <= 20:
                return data.ljust(20, b"\0").hex()
            return hashlib.sha1(
                b"mrCloud" + data + str(len(data)).encode(), usedforsecurity=False
            ).hexdigest()
        assert kind == "quickxor"
        assert path.is_file()
        return "1" * 40
