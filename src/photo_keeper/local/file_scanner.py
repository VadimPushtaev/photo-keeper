from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from photo_keeper._lean_runtime.library import Listing
    from photo_keeper.json_value import JsonValue
    from photo_keeper.layout import Layout

from photo_keeper.bindings import conversions
from photo_keeper.bindings.library import library
from photo_keeper.bindings.listings import listing_row, snapshot
from photo_keeper.local.local_file import LocalFile
from photo_keeper.storage.local_storage import LocalStorage


class LocalFileScanner:
    def __init__(self, *, layouts: Sequence[Layout], recursive: bool) -> None:
        self.layouts = layouts
        self.recursive = recursive

    def files(self) -> Iterator[LocalFile]:
        plan = None
        for layout in self.layouts:
            plan = layout.discover(plan)
        if plan is None:
            return
        for slot, (root_bytes, base_bytes) in enumerate(library.scan_roots(plan)):
            root = conversions.path(root_bytes)
            base = conversions.path(base_bytes)
            LocalStorage.check_path(root=root, path=base)
            for directory, children, filenames in base.walk(on_error=self._ignore_missing):
                relative, excluded = library.scan_directory(
                    plan, slot, conversions.directory_parts(directory)
                )
                relative_dir = conversions.path(relative)
                if excluded:
                    blocked = {name.decode("utf-8", "surrogatepass") for name in excluded}
                    children[:] = [name for name in children if name not in blocked]
                for filename in filenames:
                    if filename.startswith(".photo-keeper"):
                        continue
                    file = directory / filename
                    if not file.is_symlink() and file.is_file():
                        yield LocalFile(
                            root=root,
                            path=file,
                            relative=relative_dir / filename,
                            plan=plan,
                            slot=slot,
                        )
                if not self.recursive:
                    break

    def snapshot(self) -> Listing:
        return snapshot(self._snapshot_rows())

    def _snapshot_rows(self) -> Iterator[dict[str, JsonValue]]:
        storage = LocalStorage()
        for item in self.files():
            LocalStorage.check_path(root=item.root, path=item.path)
            yield listing_row(
                path=item.relative,
                size=item.path.stat().st_size,
                modified=None,
                checksum=("sha256", storage.digest(path=item.path, kind="sha256")),
            )

    @staticmethod
    def _ignore_missing(exc: OSError) -> None:
        if not isinstance(exc, FileNotFoundError):
            raise exc
