import json
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.bindings.library import library
from photo_keeper.bindings.listings import folded_name
from photo_keeper.config.step_config import StepConfig
from photo_keeper.errors import KeeperError
from photo_keeper.json_value import JsonValue
from photo_keeper.layout import Layout
from photo_keeper.remote.rclone import Rclone
from tests.listing_helpers import preview_listing


@pytest.fixture
def process(monkeypatch: pytest.MonkeyPatch) -> Mock:
    run = Mock(return_value=subprocess.CompletedProcess([], 0, "[]"))
    monkeypatch.setattr(subprocess, "run", run)
    return run


def mock_listing(process: Mock, *entries: object) -> None:
    process.return_value.stdout = json.dumps(entries)


def file_entry(**changes: JsonValue) -> dict[str, JsonValue]:
    entry: dict[str, JsonValue] = {
        "Path": "Москва/Фото.jpg",
        "Size": 123,
        "ModTime": "2026-12-31T23:59:59.123456789+02:00",
        "Hashes": {"dropbox": "A" * 64},
    }
    return entry | changes


@pytest.mark.parametrize("recursive", [False, True])
def test_list_files__uses_named_remote(*, process: Mock, tmp_path: Path, recursive: bool) -> None:
    config = tmp_path / "config with spaces"
    mock_listing(process, file_entry())
    files = Rclone(config_file=config).list_files(
        source="dropbox:Camera Uploads", recursive=recursive
    )
    stamp = datetime.fromisoformat("2026-12-31T23:59:59.123456+02:00")
    step = StepConfig(
        kind="copy",
        source="cloud:",
        destination=Layout(tmp_path),
        window=(stamp, stamp + timedelta(microseconds=1)),
    )
    assert preview_listing(step, files) == ["Москва/Фото.jpg".encode()]
    index = library.upstream_index([files])
    assert library.upstream_match(index, "", "123", [("dropbox", "a" * 64)]) == (True, None)
    flags = ["--recursive"] if recursive else []
    process.assert_called_once_with(
        [
            "rclone",
            "--config",
            str(config),
            "lsjson",
            "--files-only",
            "--hash",
            *flags,
            "--",
            "dropbox:Camera Uploads",
        ],
        check=True,
        text=True,
        capture_output=True,
        input=None,
    )


def test_with_request_limit__scopes_every_command(process: Mock, tmp_path: Path) -> None:
    config = tmp_path / "rclone.conf"
    client = Rclone(config_file=config)
    limited = client.with_request_limit(0.5)
    source = "mailru:Camera Uploads"
    mock_listing(process, file_entry())
    limited.list_files(source=source, recursive=True)
    limited.download_batch(source=source, paths=[Path("Москва/Фото.jpg")], target=tmp_path)
    limited.delete_files(source=source, paths=[Path("Москва/Фото.jpg")])
    client.list_files(source="dropbox:Camera Uploads", recursive=True)

    commands = [call.args[0] for call in process.call_args_list]
    prefix = ["rclone", "--config", str(config), "--tpslimit", "0.5", "--tpslimit-burst", "1"]
    assert [command[:8] for command in commands[:3]] == [
        [*prefix, operation] for operation in ("lsjson", "copy", "delete")
    ]
    assert commands[3][:4] == ["rclone", "--config", str(config), "lsjson"]
    assert "--tpslimit" not in commands[3]


@pytest.mark.parametrize(
    ("hashes", "expected"),
    [
        ({"md5": "a" * 32}, ("md5", "a" * 32)),
        ({"sha1": "a" * 40}, ("sha1", "a" * 40)),
        ({"quickxor": "a" * 40}, ("quickxor", "a" * 40)),
        ({"mailru": "B" * 40}, ("mailru", "b" * 40)),
        ({"sha256": "b" * 64, "sha1": "a" * 40}, ("sha256", "b" * 64)),
        ({"dropbox": "bad", "md5": "a" * 32}, ("md5", "a" * 32)),
        ({"dropbox": "x" * 64}, None),
        ({"md5": True}, None),
        ({"unsupported": "a" * 32}, None),
        (None, None),
    ],
)
def test_listing_uses_available_supported_checksum(
    process: Mock, hashes: dict[str, JsonValue] | None, expected: tuple[str, str] | None
) -> None:
    mock_listing(process, file_entry(Hashes=hashes))
    index = library.upstream_index([Rclone().list_files(source="cloud:", recursive=True)])
    if expected is None:
        assert library.upstream_match(index, "", "123", []) == (True, None)
    else:
        assert library.upstream_match(index, "", "123", []) == (False, expected[0])
        assert library.upstream_match(index, "", "123", [expected]) == (True, None)


@pytest.mark.parametrize("timestamp", [None, "", "0001-01-01T00:00:00Z"])
def test_listing_can_represent_missing_modification_date(
    process: Mock, timestamp: str | None
) -> None:
    mock_listing(process, file_entry(ModTime=timestamp, Size=-1))
    files = Rclone().list_files(source="cloud:", recursive=True)
    index = library.upstream_index([files])
    assert library.upstream_match(index, "", "999", []) == (True, None)
    stamp = datetime.fromisoformat("2025-01-01T00:00:00Z")
    step = StepConfig(
        kind="copy",
        source="cloud:",
        destination=Layout(Path("/archive")),
        window=(stamp, stamp + timedelta(days=1)),
    )
    assert preview_listing(step, files) == []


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
def test_unsafe_listed_paths_are_rejected(process: Mock, name: str | None) -> None:
    mock_listing(process, file_entry(Path=name))
    with pytest.raises(KeeperError, match="unsafe file path"):
        Rclone().list_files(source="cloud:", recursive=True)


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (None, "invalid file listing"),
        (file_entry(Size=True), "invalid size"),
        (file_entry(Size="12"), "invalid size"),
        (file_entry(Size=-2), "invalid size"),
        (file_entry(ModTime="wrong"), "invalid modification date"),
        (file_entry(ModTime=123), "invalid modification date"),
        (file_entry(Hashes=["bad"]), "invalid hashes"),
    ],
)
def test_malformed_listing_fails_with_context(process: Mock, entry: object, message: str) -> None:
    mock_listing(process, entry)
    with pytest.raises(KeeperError, match=message):
        Rclone().list_files(source="cloud:", recursive=True)


@pytest.mark.parametrize(
    ("output", "message"), [("plain text", "invalid listing JSON"), ("{}", "invalid file listing")]
)
def test_invalid_listing_response_is_reported(process: Mock, output: str, message: str) -> None:
    process.return_value.stdout = output
    with pytest.raises(KeeperError, match=message):
        Rclone().list_files(source="cloud:", recursive=True)


def test_duplicate_remote_paths_are_ambiguous(process: Mock) -> None:
    mock_listing(process, file_entry(), file_entry())
    with pytest.raises(KeeperError, match="multiple files"):
        Rclone().list_files(source="cloud:", recursive=True)


@pytest.mark.parametrize("source", ["cloud:", "cloud:/", "cloud:Camera Uploads"])
def test_download_batch__passes_literal_file_paths(
    process: Mock, tmp_path: Path, source: str
) -> None:
    mock_listing(process, file_entry(Path="sub/a [file].jpg"), file_entry(Path="#Фото.jpg "))
    client = Rclone()
    client.list_files(source=source, recursive=True)
    client.download_batch(
        source=source, paths=[Path("sub/a [file].jpg"), Path("#Фото.jpg ")], target=tmp_path
    )
    process.assert_called_with(
        [
            "rclone",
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
            source,
            str(tmp_path),
        ],
        check=True,
        text=True,
        capture_output=False,
        input="sub/a [file].jpg\n#Фото.jpg \n",
    )


def test_configure__inherits_the_terminal(process: Mock) -> None:
    process.return_value.stdout = None
    Rclone().configure()
    process.assert_called_once_with(
        ["rclone", "config"], check=True, text=True, capture_output=False, input=None
    )


def test_missing_rclone_has_clear_error(process: Mock) -> None:
    process.side_effect = FileNotFoundError()
    with pytest.raises(KeeperError, match="on PATH"):
        Rclone().configure()


@pytest.mark.parametrize(
    ("stderr", "expected"), [(None, "exit 1"), ("remote missing\n", "remote missing")]
)
def test_subprocess_errors_are_reported(process: Mock, stderr: str | None, expected: str) -> None:
    process.side_effect = subprocess.CalledProcessError(1, [], stderr=stderr)
    with pytest.raises(KeeperError, match=expected):
        Rclone().list_files(source="cloud:", recursive=True)


@pytest.mark.parametrize("kind", ["quickxor", "mailru"])
def test_hashsum__uses_rclone(process: Mock, tmp_path: Path, kind: str) -> None:
    path = tmp_path / "a b.jpg"
    process.return_value.stdout = "A" * 40 + "  a b.jpg\n"
    assert Rclone().hashsum(kind=kind, path=path) == "a" * 40
    assert process.call_args.args[0] == ["rclone", "hashsum", kind, "--", str(path)]


@pytest.mark.parametrize("output", ["", "UNSUPPORTED  file", "x" * 40 + "  file"])
@pytest.mark.parametrize("kind", ["quickxor", "mailru"])
def test_provider_hash_rejects_missing_or_invalid_digest(
    process: Mock, tmp_path: Path, output: str, kind: str
) -> None:
    process.return_value.stdout = output
    with pytest.raises(KeeperError, match=f"invalid {kind}"):
        Rclone().hashsum(kind=kind, path=tmp_path / "file")


def test_listing_remote_root_excludes_the_reserved_holding_area(process: Mock) -> None:
    mock_listing(
        process,
        file_entry(Path="inbox/photo.heic"),
        file_entry(Path=".photo-keeper-cleanup/hold/photo.heic"),
    )
    index = library.upstream_index([Rclone().list_files(source="cloud:", recursive=True)])
    assert library.upstream_match(index, folded_name(Path("inbox/photo.heic")), "0", []) == (
        True,
        None,
    )
    assert library.upstream_match(
        index, folded_name(Path(".photo-keeper-cleanup/hold/photo.heic")), "0", []
    ) == (False, None)


def test_delete_files__passes_literal_verified_paths(process: Mock) -> None:
    Rclone().delete_files(
        source="cloud:Camera Uploads", paths=[Path("trip/# clip.mov"), Path("photo [1].heic")]
    )
    process.assert_called_once_with(
        [
            "rclone",
            "delete",
            "--files-from-raw",
            "-",
            "--no-traverse",
            "--no-unicode-normalization",
            "--retries",
            "1",
            "--",
            "cloud:Camera Uploads",
        ],
        check=True,
        text=True,
        capture_output=True,
        input="trip/# clip.mov\nphoto [1].heic\n",
    )


def test_delete_with_no_files_does_not_call_rclone(process: Mock) -> None:
    Rclone().delete_files(source="cloud:Camera Uploads", paths=[])
    process.assert_not_called()


@pytest.mark.parametrize("source", ["cloud:", "cloud:/", "cloud:.photo-keeper-cleanup/data"])
def test_delete_rejects_unscoped_or_recovery_folder(process: Mock, source: str) -> None:
    with pytest.raises(KeeperError, match="requires a named folder"):
        Rclone().delete_files(source=source, paths=[Path("photo.heic")])
    process.assert_not_called()


def test__manifest__preserves_order_and_literal_filenames() -> None:
    paths = [Path("trip/# photo [1].jpg"), Path("ночь.mov")]
    assert Rclone._manifest(paths) == "trip/# photo [1].jpg\nночь.mov\n"  # noqa: RUF001


def test_list_files__prefers_strongest_valid_hash(process: Mock) -> None:
    mock_listing(process, file_entry(Hashes={"sha256": "bad", "md5": "B" * 32, "sha1": "A" * 40}))
    files = Rclone().list_files(source="cloud:", recursive=True)
    index = library.upstream_index([files])
    assert library.upstream_match(index, "", "123", []) == (False, "sha1")
    assert library.upstream_match(index, "", "123", [("sha1", "a" * 40)]) == (True, None)


def test__run__preserves_exit_code_and_stderr(process: Mock) -> None:
    process.side_effect = subprocess.CalledProcessError(7, ["rclone"], stderr="access denied\n")
    with pytest.raises(KeeperError, match=r"rclone copy failed \(exit 7\): access denied"):
        Rclone()._run("copy", "--", "cloud:inbox", "archive")
