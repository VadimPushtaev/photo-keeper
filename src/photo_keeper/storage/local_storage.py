import hashlib
import stat
from pathlib import Path

from photo_keeper.errors import KeeperError
from photo_keeper.storage.dropbox_hasher import DropboxHasher


class LocalStorage:
    @staticmethod
    def check_path(*, root: Path, path: Path) -> None:
        """Refuse symlinks below the configured root, including broken symlinks."""
        try:
            relative = path.relative_to(root)
        except ValueError as exc:
            raise KeeperError("Destination path escapes the configured root.") from exc
        current = root
        for part in relative.parts:
            if part in {".", ".."}:
                raise KeeperError("Destination path escapes the configured root.")
            current /= part
            if current.is_symlink():
                raise KeeperError(f"Refusing destination symlink: {current}")

    @staticmethod
    def size(path: Path) -> int | None:
        try:
            info = path.lstat()
        except FileNotFoundError:
            return None
        if not stat.S_ISREG(info.st_mode):
            raise KeeperError(f"Destination is not a regular file: {path}")
        return info.st_size

    def digest(self, *, path: Path, kind: str) -> str:
        if kind == "dropbox":
            return DropboxHasher.hash_file(path)
        with path.open("rb") as file:
            return hashlib.file_digest(file, kind).hexdigest()

    def matches(self, *, root: Path, path: Path, size: int, digest: str) -> bool:
        self.check_path(root=root, path=path)
        return self.size(path) == size and self.digest(path=path, kind="sha256") == digest
