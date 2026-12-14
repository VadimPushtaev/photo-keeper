import hashlib
from datetime import UTC, datetime
from pathlib import Path

from photo_keeper.errors import KeeperError
from photo_keeper.remote.remote_file import RemoteFile


class FakeRclone:
    def __init__(self):
        self.entries = []
        self.payloads = {}
        self.downloads = []
        self.batches = []
        self.list_calls = []
        self.removed = []

    def add(self, *, path="photo.jpg", data=b"photo contents", **overrides):
        path = Path(path)
        metadata = {
            "path": path,
            "size": len(data),
            "modified": datetime(2025, 6, 15, 12, tzinfo=UTC),
            "checksum": ("sha256", hashlib.sha256(data).hexdigest()),
        }
        self.entries.append(RemoteFile(**(metadata | overrides)))
        self.payloads[path] = data
        return self.entries[-1]

    def list_files(self, *, source, recursive):
        self.list_calls.append((source, recursive))
        return list(self.entries)

    def delete_files(self, *, source, paths):
        self.removed.extend(paths)
        self.entries = [entry for entry in self.entries if entry.path not in paths]

    def download_batch(self, *, source, entries, target):
        self.batches.append(tuple(entry.path for entry in entries))
        failed = False
        for entry in entries:
            self.downloads.append((source, entry.path))
            data = self.payloads[entry.path]
            staged = target / entry.path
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

    def hashsum(self, *, kind, path):
        if kind == "mailru":
            data = path.read_bytes()
            if len(data) <= 20:
                return data.ljust(20, b"\0").hex()
            return hashlib.sha1(b"mrCloud" + data + str(len(data)).encode()).hexdigest()
        assert kind == "quickxor" and path.is_file()
        return "1" * 40
