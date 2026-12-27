"""Exercise the installed CLI and local rclone and ExifTool commands."""

import json
import os
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import pytest

from photo_keeper.cli import main


def png_chunk(kind: bytes, data: bytes) -> bytes:
    payload = kind + data
    return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload))


@pytest.mark.parametrize(
    ("first_output", "diagnostic"),
    [
        ("/in/nested", "step 1 output overlaps"),
        ("/staged", "step 2 from.local cannot resolve the home directory"),
    ],
    ids=["earlier-overlap", "unencodable-username"],
)
def test_check_config__unencodable_username_in_ascii_locale(
    tmp_path: Path, first_output: str, diagnostic: str
) -> None:
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { local = "/in" }\n'
        f'to = "{first_output}"\n'
        '[[chains.steps]]\ntype = "organize"\n'
        'from = { local = "~missing\\u2603/in" }\nto = "/out"\n',
        encoding="ascii",
    )
    result = subprocess.run(
        [Path(sys.executable).with_name("photo-keeper"), "--config", config, "check-config"],
        cwd=tmp_path,
        env={**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0"},
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 2, result.stderr
    assert diagnostic in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("account_directory", [r"phone\archive", "phone:archive"])
def test_check_config__relative_route_inherits_forbidden_character(
    tmp_path: Path, account_directory: str
) -> None:
    account_home = tmp_path / account_directory
    account_home.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\n'
        '[[chains.steps]]\ntype = "organize"\nfrom = { local = "/in" }\n'
        'to = "~/out"\nroutes = { video = "videos" }\n',
        encoding="ascii",
    )
    result = subprocess.run(
        [Path(sys.executable).with_name("photo-keeper"), "--config", config, "check-config"],
        cwd=tmp_path,
        env={**os.environ, "HOME": str(account_home)},
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 2, result.stdout
    assert "step 1 routes.video must be an absolute local folder" in result.stderr
    assert "Traceback" not in result.stderr


@pytest.mark.skipif(
    not shutil.which("rclone") or not shutil.which("exiftool"),
    reason="Requires rclone and ExifTool",
)
def test_real_local_rclone_remote_and_capture_year(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture
) -> None:
    inbox = tmp_path / "Camera Uploads"
    nested = inbox / "Поездка"
    nested.mkdir(parents=True)
    remote_photo = nested / "Снимок.png"
    remote_photo.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + png_chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0))
        + png_chunk(b"IDAT", zlib.compress(b"\0\xff"))
        + png_chunk(b"IEND", b"")
    )
    subprocess.run(
        [
            "exiftool",
            "-overwrite_original",
            "-EXIF:DateTimeOriginal=2021:12:31 23:59:59",
            str(remote_photo),
        ],
        check=True,
        capture_output=True,
    )
    timestamp = 1748779200  # 2025-06-01, a different year from the capture date.
    os.utime(remote_photo, (timestamp, timestamp))
    note = inbox / "# note [file].txt"
    note.write_bytes(b"sidecar")
    os.utime(note, (timestamp, timestamp))
    archive = tmp_path / "Архив"
    archive.mkdir()
    (tmp_path / "rclone.conf").write_text(f"[fixture]\ntype = alias\nremote = {tmp_path}\n")
    conf = tmp_path / "chain.toml"
    conf.write_text(
        '[rclone]\nconfig_file = "rclone.conf"\n'
        '[[chains]]\nname = "camera"\nenabled = true\nsource = "fixture:Camera Uploads"\n'
        f"destination = {json.dumps(str(archive), ensure_ascii=False)}\n"
        'subdirectory = "Камера/__raw__"\n'
        "sort_by_month = true\n"
    )
    args = ["--config", str(conf), "run", "camera"]
    assert main([*args, "--dry-run"]) == 0, caplog.text
    preview = capfd.readouterr()
    assert "planned=2" in preview.out
    assert "ETA" not in preview.err
    assert not list(archive.iterdir())
    assert main(args) == 0, caplog.text
    copied = capfd.readouterr()
    assert "copied=2" in copied.out
    assert "sorted=2, sort_unchanged=0" in copied.out
    assert "100%" in copied.err
    assert "ETA" in copied.err
    local_photo = archive / "2021/Камера/__raw__/Поездка/Снимок.png"
    assert local_photo.read_bytes() == remote_photo.read_bytes()
    assert local_photo.stat().st_mtime == timestamp
    assert (archive / "2025/Камера/__raw__/# note [file].txt").read_bytes() == b"sidecar"
    assert main(args) == 0, caplog.text
    repeat = capfd.readouterr().out
    assert "unchanged=2" in repeat
    assert "sorted=0, sort_unchanged=2" in repeat


@pytest.mark.skipif(not shutil.which("rclone"), reason="Requires rclone")
def test_chain_organize_and_cleanup_with_a_real_local_rclone_remote(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    remote = tmp_path / "remote"
    nested = remote / "Camera Uploads" / "trip"
    nested.mkdir(parents=True)
    remote_video = nested / "# clip.mov"
    remote_video.write_bytes(b"original video fixture")
    timestamp = 1752170400  # July 2025.
    os.utime(remote_video, (timestamp, timestamp))
    outside_source = remote / "leave-alone.mov"
    outside_source.write_bytes(b"outside the scoped source")
    recovery = remote / ".photo-keeper-cleanup/previous-run/keep.mov"
    recovery.parent.mkdir(parents=True)
    recovery.write_bytes(b"older recovery copy")
    archive = tmp_path / "archive"
    archive.mkdir()
    (tmp_path / "rclone.conf").write_text(f"[fixture]\ntype = alias\nremote = {remote}\n")
    config = tmp_path / "chain.toml"
    config.write_text(
        '[rclone]\nconfig_file = "rclone.conf"\n'
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "fixture:Camera Uploads" }\n'
        f"to = {json.dumps(str(archive / '{year}/phone/__raw__'))}\n"
        'date_source = "modified"\ndelete_source = true\n'
        '[[chains.steps]]\ntype = "organize"\nfrom = "previous"\n'
        f"to = {json.dumps(str(archive / '{year}/phone/{month}'))}\n"
        'date_source = "modified"\ndelete_source = true\n'
        '[chains.steps.routes]\nvideo = "video"\n',
    )
    args = ["--config", str(config), "run", "camera"]
    assert main([*args, "--dry-run"]) == 0
    assert remote_video.exists()
    assert not list(archive.iterdir())
    assert main(args) == 0
    assert "source_deleted=1, raw_deleted=1" in capfd.readouterr().out
    result = archive / "2025/phone/07/video/trip/# clip.mov"
    assert result.read_bytes() == b"original video fixture"
    assert not remote_video.exists()
    assert not (archive / "2025/phone/__raw__/trip/# clip.mov").exists()
    assert outside_source.read_bytes() == b"outside the scoped source"
    assert list(recovery.parent.parent.iterdir()) == [recovery.parent]
    assert recovery.read_bytes() == b"older recovery copy"
    assert main(args) == 0
    assert "source_deleted=0, raw_deleted=0" in capfd.readouterr().out
    assert result.is_file()


@pytest.mark.parametrize("subdir", ["trip", os.fsdecode("旅行".encode() + b"-\xff")])
def test_run__nested_route_is_copied_once_with_folder_year_and_file_month(
    tmp_path: Path, capfd: pytest.CaptureFixture[str], subdir: str
) -> None:
    inbox, stage, archive = (tmp_path / name for name in ("inbox", "stage", "archive"))
    inbox.mkdir()
    archive.mkdir()
    video = stage / "2019/video" / subdir / "clip.mov"
    photo = stage / "2019" / subdir / "cover.jpg"
    for path in (video, photo):
        path.parent.mkdir(parents=True)
        path.write_bytes(path.name.encode())
        os.utime(path, (1748779200, 1748779200))  # June 2025.
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "organize"\n'
        f'from = {{ local = "{inbox}" }}\nto = "{stage}/{{year}}"\n'
        'routes = { video = "video" }\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = "previous"\n'
        f'to = "{archive}/{{year}}/{{month}}"\ndate_source = "modified"\n'
    )
    assert main(["--config", str(config), "run", "camera"]) == 0
    assert "copied=2" in capfd.readouterr().out
    for original in (photo, video):
        assert (archive / "2019/06" / subdir / original.name).read_bytes() == original.read_bytes()
    assert not (archive / "2019/06/video").exists()


@pytest.mark.skipif(not shutil.which("rclone"), reason="Requires rclone")
def test_run__fresh_upstream_blocks_remote_deletion_by_name_or_content(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    upstream, camera, first, archive = (tmp_path / name for name in ("in", "camera", "a", "b"))
    for directory in (upstream, camera, first, archive):
        directory.mkdir()
    (upstream / "Straße.jpg").write_bytes(b"old")
    (upstream / "original.jpg").write_bytes(b"image")
    for name, data in {
        "STRASSE.jpg": b"new",
        "renamed.jpg": b"image",
        "unique.jpg": b"other",
    }.items():
        (camera / name).write_bytes(data)
    (tmp_path / "rclone.conf").write_text(f"[fixture]\ntype = alias\nremote = {tmp_path}\n")
    config = tmp_path / "chain.toml"
    config.write_text(
        '[rclone]\nconfig_file = "rclone.conf"\n[[chains]]\nname = "trip"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "fixture:in" }\n'
        f'to = "{first}"\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "fixture:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    args: list[str | Path] = [
        Path(sys.executable).with_name("photo-keeper"),
        "--config",
        config,
        "run",
        "trip",
    ]
    subprocess.run(args, check=True)
    assert "source_deleted=1" in capfd.readouterr().out
    assert {p.name for p in camera.iterdir()} == {"STRASSE.jpg", "renamed.jpg"}
    assert (archive / "unique.jpg").read_bytes() == b"other"
    for path in upstream.iterdir():
        path.unlink()
    subprocess.run([*args, "--dry-run"], check=True)
    assert "source_delete_planned=2" in capfd.readouterr().out
    assert len(list(camera.iterdir())) == 2
    subprocess.run(args, check=True)
    assert "source_deleted=2" in capfd.readouterr().out
    assert list(camera.iterdir()) == []
    assert (archive / "STRASSE.jpg").read_bytes() == b"new"
    assert (archive / "renamed.jpg").read_bytes() == b"image"
