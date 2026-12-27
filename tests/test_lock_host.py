import errno
from pathlib import Path

import pytest

from photo_keeper import _lock_host


def test_open_lock__refuses_symlink(tmp_path: Path) -> None:
    target, link = tmp_path / "target", tmp_path / "link"
    target.touch()
    link.symlink_to(target)
    with pytest.raises(OSError, check=lambda err: err.errno == errno.ELOOP):
        _lock_host.open_lock(str(link), False)  # noqa: FBT003


def test_acquire__shared_and_exclusive_interoperate(tmp_path: Path) -> None:
    path = str(tmp_path / "record")
    with (
        _lock_host.open_lock(path, True) as first,  # noqa: FBT003
        _lock_host.open_lock(path, False) as second,  # noqa: FBT003
    ):
        assert _lock_host.acquire(first, False, True)  # noqa: FBT003
        assert _lock_host.acquire(second, False, False)  # noqa: FBT003
        assert not _lock_host.acquire(first, True, False)  # noqa: FBT003
