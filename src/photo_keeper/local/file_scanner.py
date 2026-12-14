"""Run local copy and organize steps, and verify their inputs before cleanup."""

from collections.abc import Iterator, Sequence

from photo_keeper.layout import Layout
from photo_keeper.local.local_file import LocalFile
from photo_keeper.remote.remote_file import RemoteFile
from photo_keeper.storage.local_storage import LocalStorage


class LocalFileScanner:
    def __init__(self, *, layouts: Sequence[Layout], recursive: bool) -> None:
        self.layouts = layouts
        self.recursive = recursive

    def files(self) -> Iterator[LocalFile]:
        locations = {
            folder.path: (layout, folder) for layout in self.layouts for folder in layout.folders()
        }
        for layout, base in locations.values():
            LocalStorage.check_path(root=layout.root, path=base.path)
            for folder, directories, filenames in base.path.walk(on_error=self._ignore_missing):
                # A route such as {month}/video belongs to the route, not also to {month}.
                directories[:] = [name for name in directories if folder / name not in locations]
                for filename in filenames:
                    if filename.startswith(".photo-keeper"):
                        continue
                    file = folder / filename
                    if not file.is_symlink() and file.is_file():
                        yield LocalFile(layout=layout, folder=base, path=file)
                if not self.recursive:
                    break

    def snapshot(self) -> Iterator[RemoteFile]:
        storage = LocalStorage()
        for item in self.files():
            LocalStorage.check_path(root=item.layout.root, path=item.path)
            yield RemoteFile(
                path=item.relative,
                size=item.path.stat().st_size,
                modified=None,
                checksum=("sha256", storage.digest(path=item.path, kind="sha256")),
            )

    @staticmethod
    def _ignore_missing(exc: OSError) -> None:
        if not isinstance(exc, FileNotFoundError):
            raise exc
