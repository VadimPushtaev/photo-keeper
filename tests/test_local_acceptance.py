"""Public CLI cases for the local publisher, source verification and cleanup."""

import hashlib
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from photo_keeper.cli import main


def local_chain(tmp_path: Path) -> tuple[Path, Path, list[str]]:
    source = tmp_path / "source"
    archive = tmp_path / "archive"
    source.mkdir()
    archive.mkdir()
    config = tmp_path / "local.toml"
    config.write_text(
        '[[chains]]\nname = "local"\nenabled = true\n[[chains.steps]]\ntype = "copy"\n'
        f'from = {{ local = "{source}" }}\nto = "{archive}"\n'
        'date_source = "modified"\ndelete_source = true\n'
    )
    return source, archive, ["--config", str(config), "run", "local"]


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
