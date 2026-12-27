from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.cli import main
from tests.fake_rclone import FakeRclone


def test_run__failed_batch_only_publishes_and_deletes_verified_members(
    tmp_path: Path,
    remote: FakeRclone,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr("photo_keeper.command_line.Rclone", Mock(return_value=remote))
    good = remote.add(path="good.jpg", data=b"good")
    corrupt = remote.add(path="corrupt.jpg", data=b"same size")
    remote.payloads[corrupt.path] = b"bad bytes"
    unknown = remote.add(path="unknown.jpg", data=b"partial", checksum=None)
    remote.payloads[unknown.path] = OSError("transfer interrupted")
    archive = tmp_path / "archive"
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    args = ["--config", str(config), "run", "camera"]
    assert main(args) == 1
    summary = capfd.readouterr().out
    assert "copied=1" in summary
    assert "source_deleted=1" in summary
    assert "failed=2" in summary
    assert {p.name: p.read_bytes() for p in archive.iterdir() if p.is_file()} == {
        "good.jpg": b"good"
    }
    assert remote.removed == [good.path]
    assert remote.entries == [corrupt, unknown]

    remote.payloads[corrupt.path] = b"same size"
    remote.payloads[unknown.path] = b"partial"
    assert main(args) == 0
    assert (archive / "corrupt.jpg").read_bytes() == b"same size"
    assert (archive / "unknown.jpg").read_bytes() == b"partial"
    assert remote.entries == [unknown]


def test_run__invalid_listing_cannot_start_a_transfer_or_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    archive = tmp_path / "archive"
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    command = Mock(return_value='[{"Path":"a","Size":1},{"Path":"a","Size":2}]')
    monkeypatch.setattr("photo_keeper.remote.rclone.Rclone._run", command)
    assert main(["--config", str(config), "run", "camera"]) == 1
    assert "multiple files at a" in caplog.text
    command.assert_called_once_with(
        "lsjson", "--files-only", "--hash", "--recursive", "--", "cloud:camera"
    )
    assert list(archive.iterdir()) == []
