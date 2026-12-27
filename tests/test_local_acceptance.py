"""Public CLI cases for the local publisher, source verification and cleanup."""

import hashlib
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from photo_keeper.cli import main
from tests.local_cli import local_chain


def test_run__publisher_rechecks_after_another_writer_claims_the_name(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    source, archive, command = local_chain(tmp_path)
    content = b"original"
    (source / "trip.jpg").write_bytes(content)
    preferred = archive / "trip.jpg"
    link = os.link

    def race(staged: Path, target: Path) -> None:
        if Path(target) == preferred and not preferred.exists():
            preferred.write_bytes(b"other publisher")
        link(staged, target)

    with patch.object(os, "link", side_effect=race):
        assert main(command) == 0
    assert "copied=1" in capfd.readouterr().out
    alternate = archive / f"trip--{hashlib.sha256(content).hexdigest()}.jpg"
    assert alternate.read_bytes() == content
    assert preferred.read_bytes() == b"other publisher"
    assert list(source.iterdir()) == []


def test_run__existing_alternate_survives_preview_cleanup_and_retry(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    source, archive, command = local_chain(tmp_path)
    original = source / "trip.jpg"
    original.write_bytes(b"trip")
    alternate = archive / f"trip--{hashlib.sha256(b'trip').hexdigest()}.jpg"
    alternate.write_bytes(b"trip")
    assert main([*command, "--dry-run"]) == 0
    assert "raw_delete_planned=1" in capfd.readouterr().out
    assert original.read_bytes() == b"trip"
    assert main(command) == 0
    summary = capfd.readouterr().out
    assert "unchanged=1" in summary
    assert "raw_deleted=1" in summary
    assert alternate.read_bytes() == b"trip"
    assert not original.exists()
    assert not (archive / "trip.jpg").exists()
    assert main(command) == 0
    assert "raw_deleted=0" in capfd.readouterr().out


def test_run__one_unsafe_byte_path_does_not_hide_other_files(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    raw, archive, command = local_chain(tmp_path)
    name = os.fsdecode(b"camera-\xff")
    (raw / name).mkdir()
    unsafe = raw / name / "one.jpg"
    unsafe.write_bytes(b"keep")
    (archive / name).symlink_to(tmp_path / "missing", target_is_directory=True)
    (raw / "good.jpg").write_bytes(b"good")
    assert main(command) == 1
    assert str(unsafe) in caplog.text
    assert str(archive / name) in caplog.text
    assert unsafe.read_bytes() == b"keep"
    assert (archive / "good.jpg").read_bytes() == b"good"
    assert not (raw / "good.jpg").exists()
