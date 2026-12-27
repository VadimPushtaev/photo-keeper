import hashlib
import os
from collections.abc import Iterator
from contextlib import AbstractContextManager
from datetime import datetime
from pathlib import Path

import pytest

from photo_keeper.cli import main
from tests.config_command import command, counts, listed
from tests.reference_hash import reference_hash
from tests.remote_command import capture_tags, remote_config
from tests.scripted_rclone import ScriptedRclone


@pytest.fixture
def remote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ScriptedRclone:
    return ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)


@pytest.mark.parametrize("mtime", [None, "2025-03-01T04:05:06.123456+05:00"])
def test_run__capture_year_takes_priority_and_rerun_checks_local_metadata(
    tmp_path: Path, remote: ScriptedRclone, mtime: str | None
) -> None:
    config, root = remote_config(tmp_path, template="{year}/phone/__raw__")
    capture_tags(remote.directory, {"photo.jpg": {"DateTimeOriginal": "2022:07:08"}})
    row = listed("photo.jpg", "photo contents", mtime)
    remote.listing([row])
    remote.queue("copy", writes={"photo.jpg": "photo contents"})
    result = counts(command(config, "run", "camera"))
    path = root / "2022/phone/__raw__/photo.jpg"
    assert result["copied"] == 1
    assert path.read_bytes() == b"photo contents"
    if mtime:
        assert path.stat().st_mtime == datetime.fromisoformat(mtime).timestamp()
    remote.listing([row])
    assert counts(command(config, "run", "camera"))["unchanged"] == 1
    capture_tags(remote.directory, {"photo.jpg": {"DateTimeOriginal": "2023:07:08"}})
    remote.listing([row])
    remote.queue("copy", writes={"photo.jpg": "photo contents"})
    assert counts(command(config, "run", "camera"))["copied"] == 1
    assert (root / "2023/phone/__raw__/photo.jpg").read_bytes() == path.read_bytes()
    assert not list(root.glob(".photo-keeper-*"))


def test_run__modified_mode_uses_naive_utc_without_inspecting_exif(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(
        tmp_path, template="{year}", options='date_source="modified"\nrecursive=false'
    )
    row = listed("photo.jpg", "bytes", "2025-01-01T00:00:00")
    remote.listing([row])
    remote.queue("copy", writes={"photo.jpg": "bytes"})
    assert counts(command(config, "run", "camera"))["copied"] == 1
    assert (root / "2025/photo.jpg").stat().st_mtime == 1735689600
    assert "--recursive" not in remote.calls[0][0]


@pytest.mark.parametrize("kind", ["sha256", "sha1", "md5", "dropbox", "quickxor", "mailru", None])
def test_run__verified_bytes_across_providers_and_hashless_retry(
    tmp_path: Path, remote: ScriptedRclone, kind: str | None
) -> None:
    config, root = remote_config(tmp_path)
    data = b"photo contents"
    provider = kind in {"quickxor", "mailru"}
    if kind is None:
        checksums = {}
    elif kind == "dropbox":
        checksums = {kind: reference_hash(data)}
    elif provider:
        checksums = {kind: "a" * 40}
    else:
        checksums = {kind: hashlib.new(kind, data, usedforsecurity=False).hexdigest()}
    row = {"Path": "photo", "Size": len(data), "Hashes": checksums}
    for repeat in (False, True):
        remote.listing([row])
        if not repeat or kind is None:
            remote.queue("copy", writes={"photo": data.decode()})
        if provider:
            remote.queue("hashsum", stdout="A" * 40 + "  photo\n")
        result = counts(command(config, "run", "camera"))
        assert result["unchanged" if repeat else "copied"] == 1
    assert (root / "photo").read_bytes() == data


@pytest.mark.parametrize(
    "name",
    [
        "video.MOV",
        "image.HEIC",
        "image.RAW",
        "notes.xmp",
        ".hidden",
        "-option",
        "Поездка/снимок.jpg",
    ],
)
def test_run__raw_copy_keeps_types_subdirectories_and_unknown_sizes(
    tmp_path: Path, remote: ScriptedRclone, name: str
) -> None:
    config, root = remote_config(
        tmp_path, template="{year}/Камера", options='date_source="modified"'
    )
    row = listed(name, "", "2025-01-01") | {"Size": -1}
    remote.listing([row])
    remote.queue("copy", writes={name: ""})
    assert counts(command(config, "run", "camera"))["copied"] == 1
    assert (root / "2025/Камера" / name).read_bytes() == b""
    remote.listing([row])
    remote.queue("copy", writes={name: ""})
    assert counts(command(config, "run", "camera"))["unchanged"] == 1


@pytest.mark.parametrize("name", ["a.jpg", "ф" * 112 + ".jpg"])
def test_run__collision_preserves_both_files_and_reuses_alternate_after_rerun(
    tmp_path: Path, remote: ScriptedRclone, name: str
) -> None:
    config, root = remote_config(tmp_path)
    row = listed(name, "new")
    (root / name).write_bytes(b"old")
    remote.listing([row])
    remote.queue("copy", writes={name: "new"})
    assert counts(command(config, "run", "camera"))["copied"] == 1
    assert (root / name).read_bytes() == b"old"
    (alternate,) = [p for p in root.iterdir() if p != root / name]
    assert alternate.read_bytes() == b"new"
    assert len(os.fsencode(alternate.name)) <= 255
    remote.listing([row])
    assert counts(command(config, "run", "camera"))["unchanged"] == 1
    (root / name).unlink()
    remote.listing([row])
    assert counts(command(config, "run", "camera"))["unchanged"] == 1


def test_run__occupied_alternate_is_preserved(tmp_path: Path, remote: ScriptedRclone) -> None:
    config, root = remote_config(tmp_path)
    (root / "file.jpg").write_bytes(b"old")
    digest = hashlib.sha256(b"new").hexdigest()
    alt = root / f"file--{digest}.jpg"
    alt.write_bytes(b"other")
    remote.listing([listed("file.jpg", "new")])
    assert counts(command(config, "run", "camera", status=1))["failed"] == 1
    assert alt.read_bytes() == b"other"
    assert len(remote.calls) == 1


@pytest.mark.parametrize(
    ("payload", "error"),
    [
        (None, "did not download"),
        ("different size", "size verification"),
        ("bad", "checksum verification"),
    ],
)
def test_run__corrupt_batch_member_retained_and_other_file_copied(
    tmp_path: Path, remote: ScriptedRclone, payload: str | None, error: str
) -> None:
    config, root = remote_config(tmp_path)
    rows = [listed("bad", "img"), listed("good", "img")]
    remote.listing(rows)
    writes = {"good": "img"}
    if payload is not None:
        writes["bad"] = payload
    remote.queue("copy", writes=writes)
    out = command(config, "run", "camera", status=1)
    assert error in out.stderr
    assert (counts(out)["copied"], counts(out)["failed"]) == (1, 1)
    assert not (root / "bad").exists()
    assert not list(root.glob(".photo-keeper-*"))
    remote.listing(rows)
    remote.queue("copy", writes={"bad": "img"})
    assert counts(command(config, "run", "camera"))["copied"] == 1


@pytest.mark.parametrize(
    "component", ["2025", "2025/phone", "2025/phone/__raw__", "2025/phone/__raw__/photo.jpg"]
)
def test_run__rejects_symlinks_in_destination(
    tmp_path: Path, remote: ScriptedRclone, component: str
) -> None:
    config, root = remote_config(
        tmp_path, template="{year}/phone/__raw__", options='date_source="modified"'
    )
    outside = tmp_path / "outside"
    outside.mkdir()
    target = root / component
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(outside)
    remote.listing([listed("photo.jpg", "img", "2025-05-02")])
    assert "symlink" in command(config, "run", "camera", status=1).stderr
    assert list(outside.iterdir()) == []


def test_run__unrelated_blocked_year_is_ignored_when_searching_capture(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path, template="{year}/phone/__raw__")
    (root / "2003").mkdir()
    (root / "2003/phone").write_text("regular file")
    capture_tags(remote.directory, {"photo": {"DateTimeOriginal": "2022:01:02"}})
    remote.listing([listed("photo", "img", "2025-02-01")])
    remote.queue("copy", writes={"photo": "img"})
    assert counts(command(config, "run", "camera"))["copied"] == 1
    assert (root / "2022/phone/__raw__/photo").read_bytes() == b"img"


@pytest.mark.parametrize("same", [True, False])
def test_run__concurrent_winner_is_verified_before_publication(
    *,
    tmp_path: Path,
    remote: ScriptedRclone,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    same: bool,
) -> None:
    config, root = remote_config(tmp_path)
    row = listed("photo.jpg", "img")
    competing = b"img" if same else b"old"
    remote.listing([row])
    remote.queue("copy", writes={"photo.jpg": "img"})
    target = root / "photo.jpg"
    original = os.link

    def link(source: Path | str, dest: Path | str) -> None:
        if Path(dest) == target:
            target.write_bytes(competing)
        original(source, dest)

    monkeypatch.setattr(os, "link", link)
    assert main(["--config", str(config), "run", "camera"]) == 0
    output = capfd.readouterr().out
    assert f"unchanged={int(same)}" in output
    assert f"copied={int(not same)}" in output
    assert target.read_bytes() == competing
    if not same:
        assert (root / f"photo--{hashlib.sha256(b'img').hexdigest()}.jpg").read_bytes() == b"img"


def test_run__fsync_failure_prevents_publication_and_releases_staging(
    tmp_path: Path, remote: ScriptedRclone, monkeypatch: pytest.MonkeyPatch
) -> None:
    config, root = remote_config(tmp_path)
    remote.listing([listed("img", "bytes")])
    remote.queue("copy", writes={"img": "bytes"})

    def disk_error(_fd: int) -> None:
        raise OSError("disk error")

    monkeypatch.setattr(os, "fsync", disk_error)
    assert main(["--config", str(config), "run", "camera"]) == 1
    assert list(root.iterdir()) == []


def test_run__listing_error_releases_its_lock_and_does_not_transfer(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path)
    remote.queue("lsjson", status=1, stderr="listing failed")
    assert "listing failed" in command(config, "run", "camera", status=1).stderr
    remote.listing([])
    assert counts(command(config, "run", "camera"))["failed"] == 0
    assert list(root.iterdir()) == []


def test_run__interrupt_retains_published_batches_and_releases_the_next_stage(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path)
    rows = [listed(f"image-{i}", "img") for i in range(17)]
    first = {f"image-{i}": "img" for i in range(16)}
    remote.listing(rows)
    remote.queue("copy", writes=first)
    remote.queue("copy", interrupt_parent=True)
    assert "Interrupted" in command(config, "run", "camera", status=130).stderr
    assert {p.name: p.read_bytes() for p in root.iterdir()} == dict.fromkeys(first, b"img")
    remote.listing(rows)
    remote.queue("copy", writes={"image-16": "img"})
    assert counts(command(config, "run", "camera"))["copied"] == 1
    assert remote.calls[-1][1] == "image-16\n"


def test_run__plans_only_pending_files_and_continues_after_partial_batch(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path)
    (root / "present").write_bytes(b"x")
    rows = [listed("present", "x")] + [listed(f"p{i}", "x") for i in range(17)]
    rows[2].pop("Hashes")
    remote.listing(rows)
    remote.queue(
        "copy", status=1, writes={f"p{i}": "x" for i in range(2, 16)} | {"p0": "wrong", "p1": "x"}
    )
    remote.queue("copy", writes={"p16": "x"})
    result = counts(command(config, "run", "camera", status=1))
    assert (result["unchanged"], result["copied"], result["failed"]) == (1, 15, 2)
    assert [manifest for args, manifest in remote.calls if args[0] == "copy"] == [
        "".join(f"p{i}\n" for i in range(16)),
        "p16\n",
    ]
    assert not (root / "p0").exists()
    assert not (root / "p1").exists()


@pytest.mark.parametrize(
    ("date_source", "message"), [("capture", "check its capture year"), ("modified", "into ")]
)
def test_run__preview_logs_listed_size_and_leaves_archive_empty(
    tmp_path: Path, remote: ScriptedRclone, date_source: str, message: str
) -> None:
    config, root = remote_config(
        tmp_path, template="{year}", options=f'date_source="{date_source}"'
    )
    remote.listing(
        [
            {"Path": "large.mov", "Size": 2 * 1024**3, "ModTime": "2025-01-01"},
            {"Path": "unknown", "Size": -1, "ModTime": "2025-01-01"},
        ]
    )
    out = command(config, "run", "camera", "--dry-run")
    assert counts(out)["planned"] == 2
    assert "large.mov (2.0 GiB)" in out.stderr
    assert "unknown (unknown size)" in out.stderr
    assert message in out.stderr
    assert list(root.iterdir()) == []
    assert len(remote.calls) == 1


def test_run__batch_logs_largest_and_actual_sizes(tmp_path: Path, remote: ScriptedRclone) -> None:
    config, _ = remote_config(tmp_path)
    rows = [
        listed("photo", "x" * 1024),
        listed("video", "x" * 3072),
        {"Path": "unknown", "Size": -1},
    ]
    remote.listing(rows)
    remote.queue("copy", writes={"photo": "x" * 1024, "video": "x" * 3072, "unknown": "x" * 2048})
    out = command(config, "run", "camera")
    assert "batch 1/1 (3 files, 4.0 KiB listed, 1 with unknown size)" in out.stderr
    assert "Largest listed file is video (3.0 KiB)" in out.stderr
    assert "Copied photo (1.0 KiB)" in out.stderr
    assert "Copied unknown (2.0 KiB)" in out.stderr


def test_run__staging_symlink_cannot_substitute_an_outside_file(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path, options="delete_source=true")
    outside = tmp_path / "outside"
    outside.write_bytes(b"img")
    row = listed("photo", "img")
    remote.listing([row])
    remote.queue("copy", links={"photo": str(outside)})
    remote.listing([row])
    result = command(config, "run", "camera", status=1)
    assert "symlink" in result.stderr
    assert counts(result)["source_deleted"] == 0
    assert list(root.iterdir()) == []
    assert outside.read_bytes() == b"img"


def test_run__capture_lookup_caches_each_archive_directory(
    tmp_path: Path,
    remote: ScriptedRclone,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    config, root = remote_config(tmp_path, template="{year}/raw")
    archive = root / "2025/raw"
    archive.mkdir(parents=True)
    (archive / "one").write_bytes(b"img")
    remote.listing([listed(n, "img", "2025-01-02") for n in ["one", "two", "three"]])
    capture_tags(remote.directory, {"one": {"DateTimeOriginal": "2025:01:02"}})
    original = os.scandir
    scanned: list[os.stat_result] = []

    def scan(path: int | str | Path) -> AbstractContextManager[Iterator[os.DirEntry[str]]]:
        scanned.append(os.fstat(path) if isinstance(path, int) else Path(path).stat())
        return original(path)

    monkeypatch.setattr(os, "scandir", scan)
    assert main(["--config", str(config), "run", "camera", "--dry-run"]) == 0
    summary = capfd.readouterr().out
    assert "unchanged=1" in summary
    assert "planned=2" in summary
    assert sum(os.path.samestat(info, archive.stat()) for info in scanned) == 1
    assert sum(os.path.samestat(info, root.stat()) for info in scanned) == 1
    assert len(remote.calls) == 1


def test_run__capture_copy_skips_a_directory_named_like_the_photo_in_another_year(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path, template="{year}")
    unrelated = root / "2020/x.jpg"
    unrelated.mkdir(parents=True)
    capture_tags(remote.directory, {"x.jpg": {"DateTimeOriginal": "2025:06:01"}})
    remote.listing([listed("x.jpg", "img", "2025-06-02")])
    remote.queue("copy", writes={"x.jpg": "img"})

    report = counts(command(config, "run", "camera"))
    assert (report["copied"], report["failed"]) == (1, 0)
    assert unrelated.is_dir()
    assert (root / "2025/x.jpg").read_bytes() == b"img"


def test_run__cleanup_keeps_fresh_source_when_the_only_archive_candidate_is_a_directory(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path, template="{year}", options="delete_source=true")
    (root / "2020/x.jpg").mkdir(parents=True)
    remote.listing([])
    remote.listing([listed("x.jpg", "img", "2025-06-02")])

    report = counts(command(config, "run", "camera"))
    assert (report["source_deleted"], report["failed"]) == (0, 0)
    assert [args[0] for args, _ in remote.calls] == ["lsjson", "lsjson"]


def test_run__capture_lookup_avoids_provider_hash_when_archive_size_differs(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path, template="{year}")
    unrelated = root / "2020/x.jpg"
    unrelated.parent.mkdir()
    unrelated.write_bytes(b"wrong size")
    remote.listing([{"Path": "x.jpg", "Size": 1, "Hashes": {"quickxor": "a" * 40}}])

    report = counts(command(config, "run", "camera", "--dry-run"))
    assert (report["planned"], report["failed"]) == (1, 0)
    assert [args[0] for args, _ in remote.calls] == ["lsjson"]


def test_run__removes_read_only_directories_left_by_rclone_after_filing(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, root = remote_config(tmp_path)
    remote.listing([listed("sub/photo.jpg", "img")])
    remote.queue("copy", writes={"sub/photo.jpg": "img"}, read_only_directories=["sub"])

    report = counts(command(config, "run", "camera"))
    assert (report["copied"], report["failed"]) == (1, 0)
    assert (root / "sub/photo.jpg").read_bytes() == b"img"
    assert not list(root.glob(".photo-keeper-*"))
