import hashlib
from pathlib import Path

import pytest

from photo_keeper.cli import main
from tests.scripted_rclone import ScriptedRclone


@pytest.fixture
def transport(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ScriptedRclone:
    return ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)


def listed(name: str, data: bytes = b"img") -> dict[str, object]:
    return {"Path": name, "Size": len(data), "Hashes": {"sha256": hashlib.sha256(data).hexdigest()}}


def test_run__failed_batch_only_publishes_and_deletes_verified_members(
    tmp_path: Path,
    transport: ScriptedRclone,
    capfd: pytest.CaptureFixture[str],
) -> None:
    good, corrupt = listed("good.jpg", b"good"), listed("corrupt.jpg", b"same size")
    unknown = {"Path": "unknown.jpg", "Size": 7}
    transport.listing([good, corrupt, unknown])
    transport.queue(
        "copy",
        writes={"good.jpg": "good", "corrupt.jpg": "bad bytes", "unknown.jpg": "partial"},
        status=1,
    )
    transport.listing([good, corrupt, unknown])
    transport.queue("delete")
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
    assert transport.calls[-1][1] == "good.jpg\n"

    transport.listing([corrupt, unknown])
    transport.queue("copy", writes={"corrupt.jpg": "same size", "unknown.jpg": "partial"})
    transport.listing([corrupt, unknown])
    transport.queue("delete")
    assert main(args) == 0
    assert (archive / "corrupt.jpg").read_bytes() == b"same size"
    assert (archive / "unknown.jpg").read_bytes() == b"partial"
    assert transport.calls[-1][1] == "corrupt.jpg\n"


def test_run__invalid_listing_cannot_start_a_transfer_or_cleanup(
    tmp_path: Path, transport: ScriptedRclone, caplog: pytest.LogCaptureFixture
) -> None:
    archive = tmp_path / "archive"
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    rows: list[dict[str, object]] = [{"Path": "a", "Size": 1}]
    rows.extend({"Path": f"image-{i}", "Size": 1} for i in range(1000))
    rows.append({"Path": "a", "Size": 2})
    transport.listing(rows)
    assert main(["--config", str(config), "run", "camera"]) == 1
    assert "multiple files at a" in caplog.text
    assert transport.calls == [
        (["lsjson", "--files-only", "--hash", "--recursive", "--", "cloud:camera"], None)
    ]
    assert list(archive.iterdir()) == []


@pytest.mark.parametrize(
    ("upstream_size", "hashes", "deletable"),
    [(-1, {}, 0), (3, {}, 0), (4, {}, 1), (3, {"sha256": "0" * 64}, 1)],
    ids=["unknown-size", "unknown-content", "different-size", "different-content"],
)
def test_run__preview_retains_a_verified_copy_when_upstream_evidence_is_incomplete(  # noqa: PLR0913 -- CLI fixture and three table columns.
    *,
    tmp_path: Path,
    transport: ScriptedRclone,
    capfd: pytest.CaptureFixture[str],
    upstream_size: int,
    hashes: dict[str, str],
    deletable: int,
) -> None:
    first, archive = tmp_path / "first", tmp_path / "archive"
    first.mkdir()
    archive.mkdir()
    (archive / "image").write_bytes(b"img")
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:first" }\n'
        f'to = "{first}"\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    transport.listing([{"Path": "earlier", "Size": upstream_size, "Hashes": hashes}])
    transport.listing([listed("image")])
    assert main(["--config", str(config), "run", "camera", "--dry-run"]) == 0
    assert f"source_delete_planned={deletable}" in capfd.readouterr().out
    assert [args[0] for args, _ in transport.calls] == ["lsjson", "lsjson"]
    assert (archive / "image").read_bytes() == b"img"


def test_run__failed_delete_stops_before_next_verified_batch(
    tmp_path: Path, transport: ScriptedRclone, capfd: pytest.CaptureFixture[str]
) -> None:
    archive = tmp_path / "archive"
    archive.mkdir()
    names = [f"image-{i:02}" for i in range(17)]
    for name in names:
        (archive / name).write_bytes(b"img")
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    rows = [listed(name) for name in names]
    transport.listing(rows)
    transport.listing(rows)
    transport.queue("delete", status=1, stderr="delete failed")
    assert main(["--config", str(config), "run", "camera"]) == 1
    summary = capfd.readouterr().out
    assert "unchanged=17" in summary
    assert "source_deleted=0" in summary
    assert "failed=1" in summary
    assert [args[0] for args, _ in transport.calls] == ["lsjson", "lsjson", "delete"]
    assert transport.calls[-1][1] == "".join(f"{name}\n" for name in names[:16])
    assert all((archive / name).read_bytes() == b"img" for name in names)


def test_run__malformed_provider_checksum_cannot_publish_or_delete(
    tmp_path: Path, transport: ScriptedRclone, capfd: pytest.CaptureFixture[str]
) -> None:
    archive = tmp_path / "out"
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    row = {"Path": "a", "Size": 3, "Hashes": {"quickxor": "a" * 40}}
    transport.listing([row])
    transport.queue("copy", writes={"a": "img"})
    transport.queue("hashsum", stdout="a" * 40 + "\0trailing bytes  a")
    transport.listing([row])
    assert main(["--config", str(config), "run", "camera"]) == 1
    summary = capfd.readouterr().out
    assert "copied=0" in summary
    assert "source_deleted=0" in summary
    assert "failed=1" in summary
    assert [args[0] for args, _ in transport.calls] == ["lsjson", "copy", "hashsum", "lsjson"]
    assert list(archive.iterdir()) == []


def test_run__undated_filename_with_undecodable_byte_only_fails_that_file(
    tmp_path: Path,
    transport: ScriptedRclone,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    undated = "trip/\udcff.jpg"
    good = listed("ok.jpg", b"image") | {"ModTime": "2025-06-15T12:00:00Z"}
    rows = [listed(undated), good]
    transport.listing(rows)
    transport.queue("copy", writes={"ok.jpg": "image"})
    transport.listing(rows)
    transport.queue("delete")
    archive = tmp_path / "out"
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}/{{year}}"\ndate_source = "modified"\ndelete_source = true\n'
    )
    assert main(["--config", str(config), "run", "camera"]) == 1
    summary = capfd.readouterr().out
    assert "copied=1" in summary
    assert "source_deleted=1" in summary
    assert "failed=2" in summary
    assert "No usable date" in caplog.text
    assert undated in caplog.text
    assert transport.calls[-1][1] == "ok.jpg\n"
    assert (archive / "2025/ok.jpg").read_bytes() == b"image"


@pytest.mark.parametrize(
    ("third_hash", "kinds", "planned"),
    [
        ({}, ["quickxor"], 0),
        ({"mailru": "3" * 40}, ["quickxor", "mailru"], 0),
        ({"mailru": "4" * 40}, ["quickxor", "mailru"], 1),
    ],
    ids=["unknown-content", "matches", "all-different"],
)
def test_run__same_size_upstream_hashes_are_read_once_in_listing_order(  # noqa: PLR0913
    *,
    tmp_path: Path,
    transport: ScriptedRclone,
    capfd: pytest.CaptureFixture[str],
    third_hash: dict[str, str],
    kinds: list[str],
    planned: int,
) -> None:
    first, archive = tmp_path / "first", tmp_path / "archive"
    first.mkdir()
    archive.mkdir()
    (archive / "image").write_bytes(b"img")
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:first" }\n'
        f'to = "{first}"\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    upstream: list[dict[str, object]] = [
        {"Path": "one", "Size": 3, "Hashes": {"quickxor": "0" * 40}},
        {"Path": "two", "Size": 3, "Hashes": {"quickxor": "1" * 40}},
        {"Path": "three", "Size": 3, "Hashes": third_hash},
        {"Path": "four", "Size": 3, "Hashes": {"mailru": "4" * 40}},
    ]
    transport.listing(upstream)
    transport.listing([listed("image")])
    for kind in kinds:
        transport.queue(
            "hashsum", stdout={"quickxor": "2" * 40, "mailru": "3" * 40}[kind] + "  image"
        )
    assert main(["--config", str(config), "run", "camera", "--dry-run"]) == 0
    assert f"source_delete_planned={planned}" in capfd.readouterr().out
    assert [args[1:] for args, _ in transport.calls if args[0] == "hashsum"] == [
        [kind, "--", str(archive / "image")] for kind in kinds
    ]
