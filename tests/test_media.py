import json
import os
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.cli import main
from tests.local_cli import organize_command


@pytest.mark.parametrize(
    ("tags", "destination"),
    [
        ({"DateTimeOriginal": "2016:02:29 16:00:00", "CreateDate": "2025:01:01"}, "2016/02"),
        ({"CreationDate": "2017:12:31 23:59:00-08:00", "MediaCreateDate": "2018:01:01"}, "2017/12"),
        ({"DateTimeOriginal": "0000:00:00", "MediaCreateDate": "2020:02:02"}, "2020/02"),
        ({"CreateDate": "2018:01:01"}, "2018/01"),
        ({"DateTimeOriginal": "2025:02:29", "CreateDate": 2020}, "2025/07"),
        ({}, "2025/07"),
    ],
)
def test_run__prefers_first_valid_capture_tag(
    *, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tags: dict[str, object], destination: str
) -> None:
    raw, archive, command = organize_command(tmp_path)
    photo = raw / "Файл with spaces.mov"
    photo.write_bytes(b"movie")
    os.utime(photo, (1752170400, 1752170400))
    process = Mock(return_value=subprocess.CompletedProcess([], 0, json.dumps([tags])))
    monkeypatch.setattr(subprocess, "run", process)
    assert main(command) == 0
    assert (archive / destination / "video" / photo.name).read_bytes() == b"movie"
    assert process.call_args.args[0][-1] == str(photo)


@pytest.mark.parametrize(
    ("output", "code"),
    [
        ("", 1),
        ("[]", 0),
        ("{}", 0),
        ('{"x":true}', 0),
        ("[1]", 0),
        ("[{}]", 2),
        ('[{"DateTimeOriginal":"2024:05:20"}]\x00error', 0),
    ],
)
def test_run__invalid_exiftool_reply_preserves_input(
    *, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, output: str, code: int
) -> None:
    raw, archive, command = organize_command(tmp_path, delete=True)
    photo = raw / "photo.jpg"
    photo.write_bytes(b"image")
    monkeypatch.setattr(
        "subprocess.run", Mock(return_value=subprocess.CompletedProcess([], code, output))
    )
    assert main(command) == 1
    assert photo.read_bytes() == b"image"
    assert not list(archive.rglob("*.jpg"))


def test_run__unsupported_metadata_falls_back_to_mtime(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, archive, command = organize_command(tmp_path)
    photo = raw / "unknown.bin"
    photo.write_bytes(b"unknown")
    os.utime(photo, (1752170400, 1752170400))
    monkeypatch.setattr(
        "subprocess.run", Mock(return_value=subprocess.CompletedProcess([], 1, "[{}]"))
    )
    assert main(command) == 0
    assert (archive / "2025/07/unknown.bin").is_file()


def test_run__missing_exiftool_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    raw, _, command = organize_command(tmp_path)
    (raw / "video.mov").touch()
    monkeypatch.setattr("subprocess.run", Mock(side_effect=FileNotFoundError()))
    assert main(command) == 1
    assert "ExifTool is required" in caplog.text
