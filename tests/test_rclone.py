import hashlib
import json
from pathlib import Path

import pytest

from photo_keeper.cli import main
from tests.config_command import command, counts, listed
from tests.remote_command import remote_config
from tests.scripted_rclone import ScriptedRclone


@pytest.fixture
def remote(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ScriptedRclone:
    return ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)


@pytest.mark.parametrize("recursive", [False, True])
def test_run__listing_uses_named_config_literal_remote_and_precise_window(
    *, tmp_path: Path, remote: ScriptedRclone, recursive: bool
) -> None:
    config, _ = remote_config(
        tmp_path,
        source="cloud:Camera Uploads",
        rclone_config=True,
        options=f"recursive = {json.dumps(recursive)}\nrequests_per_second = 0.5\n"
        "window = {modified_from = 2026-12-31T23:59:59.123456+02:00, "
        "modified_before = 2026-12-31T23:59:59.123457+02:00}\n",
    )
    remote.listing([listed("Москва/file", "xyz", "2026-12-31T23:59:59.123456789+02:00")])
    assert counts(command(config, "run", "camera", "--dry-run"))["planned"] == 1
    assert remote.calls == [
        (
            [
                "--config",
                str(tmp_path / "config with spaces"),
                "--tpslimit",
                "0.5",
                "--tpslimit-burst",
                "1",
                "lsjson",
                "--files-only",
                "--hash",
                *(["--recursive"] if recursive else []),
                "--",
                "cloud:Camera Uploads",
            ],
            None,
        )
    ]


@pytest.mark.parametrize(
    "name",
    [
        "",
        ".",
        "..",
        "dir/../photo",
        "dir//photo",
        "/root/file",
        "C:photo",
        "a\\b",
        "line\nfeed",
        None,
    ],
)
def test_run__unsafe_listing_name_cannot_start_a_transfer(
    tmp_path: Path, remote: ScriptedRclone, name: str | None
) -> None:
    config, root = remote_config(tmp_path)
    remote.listing([{"Path": name, "Size": 0}])
    assert "unsafe file path" in command(config, "run", "camera", status=1).stderr
    assert len(remote.calls) == 1
    assert not list(root.glob(".photo-keeper-*"))


@pytest.mark.parametrize(
    ("wire", "message"),
    [
        ("garbage", "invalid listing JSON"),
        ('[{"Path":"a","Size":' + "1" * 5000 + "}]", "invalid listing JSON"),
        ("{}", "invalid file listing"),
        ("[null]", "invalid file listing"),
        ('[{"Path":"a","Size":true}]', "invalid size"),
        ('[{"Path":"a","Size":"12"}]', "invalid size"),
        ('[{"Path":"a","Size":-2}]', "invalid size"),
        ('[{"Path":"a","Size":1,"ModTime":"wrong"}]', "invalid modification date"),
        ('[{"Path":"a","Size":1,"ModTime":123}]', "invalid modification date"),
        ('[{"Path":"a","Size":1,"Hashes":["bad"]}]', "invalid hashes"),
        ('[{"Path":"a","Size":1},]', "invalid listing JSON"),
        ("[] trailing", "invalid listing JSON"),
        ('[{"Path":"../bad","Size":0},broken]', "invalid listing JSON"),
    ],
)
def test_run__rejects_malformed_listing_before_transfers(
    tmp_path: Path, remote: ScriptedRclone, wire: str, message: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PYTHONINTMAXSTRDIGITS", "4300")
    config, _ = remote_config(tmp_path)
    remote.queue("lsjson", stdout=wire)
    assert message in command(config, "run", "camera", status=1).stderr
    assert len(remote.calls) == 1


@pytest.mark.parametrize("missing", [None, "", "0001-01-01T00:00:00Z"])
def test_run__window_skips_a_missing_modification_date(
    tmp_path: Path, remote: ScriptedRclone, missing: str | None
) -> None:
    config, _ = remote_config(
        tmp_path,
        options="window = {modified_from = 2025-01-01T00:00:00Z, "
        "modified_before = 2025-02-01T00:00:00Z}",
    )
    remote.listing([{"Path": "a", "Size": -1, "ModTime": missing}])
    out = command(config, "run", "camera", "--dry-run")
    assert counts(out)["planned"] == 0
    assert "1 without a modification time" in out.stderr


@pytest.mark.parametrize(
    ("source", "expected"), [("cloud:", 1), ("cloud:/", 1), ("cloud:camera", 2)]
)
def test_run__excludes_the_recovery_area_only_at_remote_root(
    tmp_path: Path, remote: ScriptedRclone, source: str, expected: int
) -> None:
    config, _ = remote_config(tmp_path, source=source)
    remote.listing([listed("ordinary", "x"), listed(".PHOTO-KEEPER-cleanup/previous/photo", "x")])
    assert counts(command(config, "run", "camera", "--dry-run"))["planned"] == expected


def test_run__literal_manifests_and_per_step_rate_apply_to_copy_and_delete(
    tmp_path: Path, remote: ScriptedRclone
) -> None:
    config, _ = remote_config(tmp_path, options="delete_source = true\nrequests_per_second = 0.5")
    names = ["sub/# photo [1].jpg", "ночь .mov "]
    rows = [listed(n, "img") for n in names]
    remote.listing(rows)
    remote.queue("copy", writes=dict.fromkeys(names, "img"))
    remote.listing(rows)
    remote.queue("delete")
    assert counts(command(config, "run", "camera"))["source_deleted"] == 2
    prefix = ["--tpslimit", "0.5", "--tpslimit-burst", "1"]
    assert all(args[:4] == prefix for args, _ in remote.calls)
    copy, files = remote.calls[1]
    assert copy[4:-1] == [
        "copy",
        "--files-from-raw",
        "-",
        "--no-traverse",
        "--no-unicode-normalization",
        "--transfers",
        "4",
        "--stats",
        "5s",
        "--stats-one-line",
        "--stats-log-level",
        "NOTICE",
        "--",
        "cloud:camera",
    ]
    deleted, verified = remote.calls[3]
    assert deleted[4:] == [
        "delete",
        "--files-from-raw",
        "-",
        "--no-traverse",
        "--no-unicode-normalization",
        "--retries",
        "1",
        "--",
        "cloud:camera",
    ]
    assert files == verified == "".join(f"{n}\n" for n in names)


@pytest.mark.parametrize("kind", ["quickxor", "mailru"])
@pytest.mark.parametrize("bad", ["", "UNSUPPORTED  file", "x" * 40 + "  file"])
def test_run__invalid_provider_digest_keeps_source(
    tmp_path: Path, remote: ScriptedRclone, kind: str, bad: str
) -> None:
    config, root = remote_config(tmp_path, options="delete_source = true")
    row = {"Path": "a b", "Size": 1, "Hashes": {kind: "A" * 40}}
    remote.listing([row])
    remote.queue("copy", writes={"a b": "x"})
    remote.queue("hashsum", stdout=bad)
    remote.listing([row])
    out = command(config, "run", "camera", status=1)
    assert f"invalid {kind} checksum" in out.stderr
    assert not (root / "a b").exists()
    assert [args[0] for args, _ in remote.calls] == ["lsjson", "copy", "hashsum", "lsjson"]


def test_run__prefers_strongest_valid_digest(tmp_path: Path, remote: ScriptedRclone) -> None:
    config, root = remote_config(tmp_path)
    (root / "a").write_bytes(b"xyz")
    remote.listing(
        [
            {
                "Path": "a",
                "Size": 3,
                "Hashes": {
                    "sha256": "bad",
                    "sha1": hashlib.sha1(b"xyz", usedforsecurity=False).hexdigest().upper(),
                    "md5": "0" * 32,
                },
            }
        ]
    )
    assert counts(command(config, "run", "camera", "--dry-run"))["unchanged"] == 1


@pytest.mark.parametrize("diagnostic", ["", "remote missing", "\u00a0before\x00after\u00a0"])
def test_run__rclone_exit_status_and_stderr(
    tmp_path: Path, remote: ScriptedRclone, diagnostic: str
) -> None:
    config, _ = remote_config(tmp_path)
    remote.queue("lsjson", status=7, stderr=diagnostic)
    out = command(config, "run", "camera", status=1)
    assert (
        f"rclone lsjson failed (exit 7){': ' if diagnostic else ''}{diagnostic.strip()}"
        in out.stderr
    )


def test_run__duplicate_diagnostic_preserves_undecodable_name(
    tmp_path: Path, remote: ScriptedRclone, caplog: pytest.LogCaptureFixture
) -> None:
    config, _ = remote_config(tmp_path)
    name = "bad-\udcff"
    rows = [listed(name, "img"), listed(name, "other")]
    remote.listing(rows)
    assert main(["--config", str(config), "run", "camera"]) == 1
    assert f"multiple files at {name}." in caplog.text
    assert len(remote.calls) == 1
