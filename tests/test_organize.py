import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import BinaryIO
from unittest.mock import Mock

import pytest

from photo_keeper.cli import main
from tests.local_cli import legacy_command, organize_command
from tests.scripted_rclone import ScriptedRclone


@pytest.fixture
def transport(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ScriptedRclone:
    return ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)


def raw_file(root: Path, name: str = "picture.heic", data: bytes = b"media") -> Path:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, ns=(1752170400123456789, 1752170400123456789))
    return path


def entry(name: str = "photo.heic", data: bytes = b"media") -> dict[str, object]:
    return {
        "Path": name,
        "Size": len(data),
        "ModTime": "2025-06-15T12:00:00Z",
        "Hashes": {"sha256": hashlib.sha256(data).hexdigest()},
    }


@pytest.mark.parametrize(
    ("name", "camera", "expected"),
    [
        ("photo.HEIC", False, "photo.HEIC"),
        ("photo.jpg", True, "photo.jpg"),
        ("download.JPEG", False, "pics/download.JPEG"),
        ("nested/download.jpg", False, "pics/nested/download.jpg"),
        ("screen.PNG", True, "screen/screen.PNG"),
        ("clip.MOV", False, "video/clip.MOV"),
        ("clip.m\u212av", False, "video/clip.m\u212av"),
        ("clip.mp4", False, "video/clip.mp4"),
        ("sidecar.xmp", False, "sidecar.xmp"),
        ("download.webp", False, "download.webp"),
    ],
)
def test_run__routes_preserving_bytes_nanoseconds_and_original(
    *, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, camera: bool, expected: str
) -> None:
    raw, archive, command = organize_command(tmp_path)
    photo = raw_file(raw, name)
    tags = {"DateTimeOriginal": "2025:08:31", "Model": "Nikon" if camera else ""}
    monkeypatch.setattr(
        "subprocess.run", Mock(return_value=subprocess.CompletedProcess([], 0, json.dumps([tags])))
    )
    assert main(command) == 0
    destination = archive / "2025/08" / expected
    assert destination.read_bytes() == photo.read_bytes()
    assert destination.stat().st_mtime_ns == photo.stat().st_mtime_ns
    assert destination.stat().st_ino != photo.stat().st_ino
    assert main(command) == 0


def test_run__jpeg_with_only_unicode_whitespace_in_camera_tags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, archive, command = organize_command(tmp_path, date_source="modified")
    photo = raw_file(raw, "web.jpg")
    tags = json.dumps([{"Make": "\u00a0", "Model": "\u3000"}])
    monkeypatch.setattr(
        "subprocess.run", Mock(return_value=subprocess.CompletedProcess([], 0, tags))
    )
    assert main(command) == 0
    assert (archive / "2025/07/pics/web.jpg").read_bytes() == photo.read_bytes()


@pytest.mark.parametrize(("name", "called"), [("photo.jpg", True), ("photo.heic", False)])
def test_run__modified_mode_reads_only_camera_tags_when_routing_jpeg(
    *, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, called: bool
) -> None:
    raw, archive, command = organize_command(tmp_path, date_source="modified")
    raw_file(raw, name)
    process = Mock(
        return_value=subprocess.CompletedProcess(
            [], 0, '[{"Make":"Nikon","DateTimeOriginal":"2019:01:01"}]'
        )
    )
    monkeypatch.setattr("subprocess.run", process)
    assert main(command) == 0
    assert process.called == called
    assert (archive / "2025/07" / name).is_file()


def test_run__archive_symlink_is_never_followed(tmp_path: Path) -> None:
    raw, archive, command = organize_command(tmp_path, date_source="modified", delete=True)
    photo = raw_file(raw)
    outside = tmp_path / "outside"
    outside.mkdir()
    (archive / "2025").symlink_to(outside)
    assert main(command) == 1
    assert photo.is_file()
    assert not list(outside.iterdir())


def test_run__skips_symlink_files_and_directories(tmp_path: Path) -> None:
    raw, archive, command = organize_command(tmp_path, date_source="modified")
    photo = raw_file(raw)
    (raw / "other.heic").symlink_to(photo)
    (raw / "elsewhere").symlink_to(tmp_path)
    assert main(command) == 0
    assert list((archive / "2025/07").iterdir()) == [archive / "2025/07" / photo.name]


def test_run__source_changed_during_copy_preserves_source_and_cleans_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, archive, command = organize_command(tmp_path, date_source="modified", delete=True)
    photo = raw_file(raw)
    original = shutil.copyfileobj

    def change(src: BinaryIO, dest: BinaryIO, length: int) -> None:
        photo.write_bytes(b"edited")
        original(src, dest, length)

    monkeypatch.setattr(shutil, "copyfileobj", change)
    assert main(command) == 1
    assert photo.read_bytes() == b"edited"
    assert not list((archive / "2025/07").iterdir())


@pytest.mark.parametrize(
    ("source", "raw"), [(False, False), (True, False), (False, True), (True, True)]
)
def test_run__legacy_deletion_flags_and_terminal_archive(
    *,
    tmp_path: Path,
    transport: ScriptedRclone,
    capfd: pytest.CaptureFixture[str],
    source: bool,
    raw: bool,
) -> None:
    phone, command = legacy_command(tmp_path, source=source, raw=raw)
    row = entry()
    transport.listing([row])
    transport.queue("copy", writes={"photo.heic": "media"})
    if source:
        transport.listing([row])
        transport.queue("delete")
    if raw:
        transport.listing([] if source else [row])
    assert main(command) == 0
    out = capfd.readouterr().out
    assert f"source_deleted={int(source)}, raw_deleted={int(source and raw)}" in out
    assert (phone / "__raw__/photo.heic").exists() == (not (source and raw))
    assert (phone / "06/photo.heic").read_bytes() == b"media"
    if source:
        assert any(
            manifest == "photo.heic\n" for args, manifest in transport.calls if args[0] == "delete"
        )


def test_run__raw_output_is_terminal_without_organize(
    tmp_path: Path, transport: ScriptedRclone
) -> None:
    phone, command = legacy_command(tmp_path, source=True, raw=True, sort=False)
    transport.listing([entry()])
    transport.queue("copy", writes={"photo.heic": "media"})
    transport.listing([entry()])
    transport.queue("delete")
    assert main(command) == 0
    assert (phone / "__raw__/photo.heic").read_bytes() == b"media"


@pytest.mark.parametrize(
    ("upstream", "retained"),
    [
        ({"Path": "PICTURE.HEIC", "Size": 1}, True),
        (entry("renamed", b"media"), True),
        ({"Path": "renamed", "Size": 5}, True),
        ({"Path": "renamed", "Size": -1}, True),
        ({"Path": "renamed", "Size": 5, "Hashes": {"md5": "1" * 32}}, False),
    ],
)
def test_run__fresh_listing_decides_local_cleanup(
    *, tmp_path: Path, transport: ScriptedRclone, upstream: dict[str, object], retained: bool
) -> None:
    phone, command = legacy_command(tmp_path, raw=True)
    photo = raw_file(phone / "__raw__")
    transport.listing([])
    transport.listing([upstream])
    assert main(command) == 0
    assert photo.exists() == retained
    assert (phone / "07/picture.heic").read_bytes() == b"media"


@pytest.mark.parametrize("side", ["raw", "archive"])
def test_run__local_cleanup_requires_both_fresh_digests(
    tmp_path: Path, transport: ScriptedRclone, side: str
) -> None:
    phone, command = legacy_command(tmp_path, raw=True)
    photo = raw_file(phone / "__raw__")
    archived = phone / "07/picture.heic"
    changed = photo if side == "raw" else archived
    transport.listing([])
    transport.queue("lsjson", stdout="[]", changes={str(changed): "other"})
    assert main(command) == 1
    assert photo.is_file()
    assert archived.is_file()
    assert changed.read_bytes() == b"other"


@pytest.mark.parametrize("side", ["raw", "remote"])
def test_run__remote_cleanup_reads_listing_and_output_again(
    tmp_path: Path, transport: ScriptedRclone, side: str
) -> None:
    phone, command = legacy_command(tmp_path, source=True)
    raw = phone / "__raw__/photo.heic"
    transport.listing([entry()])
    transport.queue("copy", writes={"photo.heic": "media"})
    transport.queue(
        "lsjson",
        stdout=json.dumps([entry(data=b"other" if side == "remote" else b"media")]),
        changes={str(raw): "other"} if side == "raw" else {},
    )
    assert main(command) == 0
    assert [args[0] for args, _ in transport.calls] == ["lsjson", "copy", "lsjson"]
    assert raw.read_bytes() == (b"other" if side == "raw" else b"media")


def test_run__hashless_remote_keeps_raw_and_source(
    tmp_path: Path, transport: ScriptedRclone
) -> None:
    phone, command = legacy_command(tmp_path, source=True, raw=True)
    row = entry()
    del row["Hashes"]
    transport.listing([row])
    transport.queue("copy", writes={"photo.heic": "media"})
    transport.listing([row])
    transport.listing([row])
    assert main(command) == 0
    assert (phone / "__raw__/photo.heic").read_bytes() == b"media"
    assert (phone / "06/photo.heic").is_file()
    assert all(args[0] != "delete" for args, _ in transport.calls)


def test_run__cleanup_rechecks_after_a_transfer_error(
    tmp_path: Path, transport: ScriptedRclone
) -> None:
    phone, command = legacy_command(tmp_path, source=True)
    photo = raw_file(phone / "__raw__")
    transport.listing([entry("different.heic")])
    transport.queue("copy", status=1)
    transport.listing([entry("different.heic")])
    assert main(command) == 1
    assert photo.is_file()
    assert (phone / "07/picture.heic").is_file()
    assert [args[0] for args, _ in transport.calls] == ["lsjson", "copy", "lsjson"]


def test_run__preview_only_plans_cleanup_with_present_prerequisites(
    tmp_path: Path, transport: ScriptedRclone, capfd: pytest.CaptureFixture[str]
) -> None:
    phone, command = legacy_command(tmp_path, source=True, raw=True)
    raw = phone / "__raw__"
    media = raw_file(raw, "image.heic", b"media")
    local = raw_file(raw, "source-absent.heic", b"other")
    pending = raw_file(raw, "month-absent.heic", b"new")
    raw_file(phone / "07", media.name, b"media")
    raw_file(phone / "07", local.name, b"other")
    transport.listing([entry(media.name), entry("raw-absent.heic", b"download")])
    assert main([*command, "--dry-run"]) == 0
    summary = capfd.readouterr().out
    assert "planned=1," in summary
    assert "sort_planned=1," in summary
    assert "source_deleted=0, raw_deleted=0," in summary
    assert "source_delete_planned=1, raw_delete_planned=1" in summary
    assert all(p.exists() for p in (media, local, pending))
    assert not (phone / "07" / pending.name).exists()
    assert [args[0] for args, _ in transport.calls] == ["lsjson"]
