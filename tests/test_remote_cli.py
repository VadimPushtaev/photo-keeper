import hashlib
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.cli import main
from photo_keeper.errors import KeeperError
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
    rows = [{"Path": "a", "Size": 1}]
    rows.extend({"Path": f"image-{i}", "Size": 1} for i in range(1000))
    rows.append({"Path": "a", "Size": 2})
    command = Mock(return_value=json.dumps(rows))
    monkeypatch.setattr("photo_keeper.remote.rclone.Rclone._run", command)
    assert main(["--config", str(config), "run", "camera"]) == 1
    assert "multiple files at a" in caplog.text
    command.assert_called_once_with(
        "lsjson", "--files-only", "--hash", "--recursive", "--", "cloud:camera"
    )
    assert list(archive.iterdir()) == []


@pytest.mark.parametrize(
    ("upstream_size", "hashes", "deletable"),
    [(-1, {}, 0), (3, {}, 0), (4, {}, 1), (3, {"sha256": "0" * 64}, 1)],
    ids=["unknown-size", "unknown-content", "different-size", "different-content"],
)
def test_run__preview_retains_a_verified_copy_when_upstream_evidence_is_incomplete(  # noqa: PLR0913 -- CLI fixture and three table columns.
    *,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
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
    command = Mock(
        side_effect=[
            json.dumps([{"Path": "earlier", "Size": upstream_size, "Hashes": hashes}]),
            json.dumps(
                [
                    {
                        "Path": "image",
                        "Size": 3,
                        "Hashes": {"sha256": hashlib.sha256(b"img").hexdigest()},
                    }
                ]
            ),
        ]
    )
    monkeypatch.setattr("photo_keeper.remote.rclone.Rclone._run", command)
    assert main(["--config", str(config), "run", "camera", "--dry-run"]) == 0
    assert f"source_delete_planned={deletable}" in capfd.readouterr().out
    assert [call.args[0] for call in command.call_args_list] == ["lsjson", "lsjson"]
    assert (archive / "image").read_bytes() == b"img"


def test_run__failed_delete_stops_before_next_verified_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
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
    rows = json.dumps(
        [
            {"Path": name, "Size": 3, "Hashes": {"sha256": hashlib.sha256(b"img").hexdigest()}}
            for name in names
        ]
    )
    command = Mock(side_effect=[rows, rows, KeeperError("delete failed")])
    monkeypatch.setattr("photo_keeper.remote.rclone.Rclone._run", command)
    assert main(["--config", str(config), "run", "camera"]) == 1
    summary = capfd.readouterr().out
    assert "unchanged=17" in summary
    assert "source_deleted=0" in summary
    assert "failed=1" in summary
    assert [call.args[0] for call in command.call_args_list] == ["lsjson", "lsjson", "delete"]
    assert command.call_args.kwargs["input_text"].splitlines() == names[:16]
    assert all((archive / name).read_bytes() == b"img" for name in names)


def test_run__malformed_provider_checksum_cannot_publish_or_delete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    archive = tmp_path / "out"
    archive.mkdir()
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { rclone = "cloud:camera" }\n'
        f'to = "{archive}"\ndelete_source = true\n'
    )
    calls = []

    def transport(*args: str, **_kwargs: object) -> str:
        calls.append(args[0])
        if args[0] == "lsjson":
            return json.dumps([{"Path": "a", "Size": 3, "Hashes": {"quickxor": "a" * 40}}])
        if args[0] == "copy":
            (Path(args[-1]) / "a").write_bytes(b"img")
            return ""
        if args[0] == "hashsum":
            return "a" * 40 + "\0trailing bytes  a"
        raise AssertionError(f"Unexpected rclone operation {args[0]}")

    monkeypatch.setattr("photo_keeper.remote.rclone.Rclone._run", staticmethod(transport))
    assert main(["--config", str(config), "run", "camera"]) == 1
    summary = capfd.readouterr().out
    assert "copied=0" in summary
    assert "source_deleted=0" in summary
    assert "failed=1" in summary
    assert calls == ["lsjson", "copy", "hashsum", "lsjson"]
    assert list(archive.iterdir()) == []


def test_run__undated_filename_with_undecodable_byte_only_fails_that_file(
    tmp_path: Path,
    remote: FakeRclone,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setattr("photo_keeper.command_line.Rclone", Mock(return_value=remote))
    undated = remote.add(path="trip/\udcff.jpg", modified=None)
    good = remote.add(path="ok.jpg", data=b"image")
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
    assert str(undated.path) in caplog.text
    assert remote.removed == [good.path]
    assert remote.entries == [undated]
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
    monkeypatch: pytest.MonkeyPatch,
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
    upstream = [
        {"Path": "one", "Size": 3, "Hashes": {"quickxor": "0" * 40}},
        {"Path": "two", "Size": 3, "Hashes": {"quickxor": "1" * 40}},
        {"Path": "three", "Size": 3, "Hashes": third_hash},
        {"Path": "four", "Size": 3, "Hashes": {"mailru": "4" * 40}},
    ]
    listed = [
        {"Path": "image", "Size": 3, "Hashes": {"sha256": hashlib.sha256(b"img").hexdigest()}}
    ]
    hashed = []

    def transport(*args: str) -> str:
        if args[0] == "lsjson":
            return json.dumps(upstream if args[-1] == "cloud:first" else listed)
        assert args[0] == "hashsum"
        assert Path(args[-1]) == archive / "image"
        hashed.append(args[1])
        return {"quickxor": "2" * 40, "mailru": "3" * 40}[args[1]] + "  image"

    monkeypatch.setattr("photo_keeper.remote.rclone.Rclone._run", staticmethod(transport))
    assert main(["--config", str(config), "run", "camera", "--dry-run"]) == 0
    assert f"source_delete_planned={planned}" in capfd.readouterr().out
    assert hashed == kinds
