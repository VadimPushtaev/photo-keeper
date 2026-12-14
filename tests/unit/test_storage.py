import hashlib
import os
from pathlib import Path

import pytest

from photo_keeper.errors import KeeperError
from photo_keeper.storage.file_publisher import FilePublisher
from photo_keeper.storage.local_storage import LocalStorage
from photo_keeper.storage.remote_checksum_storage import RemoteChecksumStorage
from tests.fake_rclone import FakeRclone


class TestLocalStorage:
    def test_check_path__rejects_broken_symlink_in_ancestor(self, tmp_path: Path) -> None:
        link = tmp_path / "alias"
        link.symlink_to(tmp_path / "missing", target_is_directory=True)
        with pytest.raises(KeeperError, match="symlink"):
            LocalStorage.check_path(root=tmp_path, path=link / "photo.jpg")

    def test_size(self, tmp_path: Path) -> None:
        path = tmp_path / "photo"
        assert LocalStorage.size(path) is None
        path.write_bytes(b"")
        assert LocalStorage.size(path) == 0
        with pytest.raises(KeeperError, match="not a regular file"):
            LocalStorage.size(tmp_path)

    def test_digest(self, tmp_path: Path) -> None:
        path = tmp_path / "file"
        path.write_bytes(b"abc")
        assert LocalStorage().digest(path=path, kind="sha256") == hashlib.sha256(b"abc").hexdigest()

    def test_matches__requires_size_and_digest(self, tmp_path: Path) -> None:
        path = tmp_path / "file"
        path.write_bytes(b"abc")
        storage = LocalStorage()
        digest = hashlib.sha256(b"abc").hexdigest()
        assert storage.matches(root=tmp_path, path=path, size=3, digest=digest)
        assert not storage.matches(root=tmp_path, path=path, size=2, digest=digest)
        assert not storage.matches(root=tmp_path, path=path, size=3, digest="0" * 64)


class TestRemoteChecksumStorage:
    def test_digest__uses_provider_for_mailru(self, tmp_path: Path, remote: FakeRclone) -> None:
        path = tmp_path / "file"
        path.write_bytes(b"abc")
        storage = RemoteChecksumStorage(client=remote)
        assert storage.digest(path=path, kind="mailru") == b"abc".ljust(20, b"\0").hex()
        assert storage.digest(path=path, kind="sha256") == hashlib.sha256(b"abc").hexdigest()


class TestFilePublisher:
    def test_alternate__keeps_long_unicode_names_distinct(self, tmp_path: Path) -> None:
        stem = "猫" * 80
        names = [
            FilePublisher.alternate(target=tmp_path / f"{stem}{suffix}.jpg", digest="a" * 64)
            for suffix in ("x", "y")
        ]
        assert names[0] != names[1]
        for name in names:
            assert name.parent == tmp_path
            assert len(os.fsencode(name.name)) <= 255
            assert name.name.endswith("--" + "a" * 64 + ".jpg")

    def test_choose__reuses_verified_alternate_after_original_is_removed(
        self, tmp_path: Path
    ) -> None:
        publisher = FilePublisher(root=tmp_path, storage=LocalStorage())
        target = tmp_path / "photo.jpg"
        digest = hashlib.sha256(b"new").hexdigest()
        alternate = tmp_path / f"photo--{digest}.jpg"
        alternate.write_bytes(b"new")
        assert publisher.choose(target=target, size=3, checksum=("sha256", digest)) == (
            alternate,
            True,
        )

    def test_publish__preserves_a_concurrent_winner(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        target = tmp_path / "photo.jpg"
        staged = tmp_path / "staged"
        staged.write_bytes(b"new")
        digest = hashlib.sha256(b"new").hexdigest()
        link = os.link

        def publish_competing_file(source: Path, destination: Path) -> None:
            if destination == target:
                target.write_bytes(b"old")
            link(source, destination)

        monkeypatch.setattr(os, "link", publish_competing_file)
        result = FilePublisher(root=tmp_path, storage=LocalStorage()).publish(
            preferred=target, staged=staged, size=3, checksum=("sha256", digest)
        )
        alternate = tmp_path / f"photo--{digest}.jpg"
        assert result == (alternate, False)
        assert target.read_bytes() == b"old"
        assert alternate.read_bytes() == b"new"
