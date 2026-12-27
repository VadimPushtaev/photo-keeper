from pathlib import Path

import pytest

from tests.config_command import command, listed, rejected
from tests.scripted_rclone import ScriptedRclone


def test_load__multiple_chains(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        '[[chains]]\nname = "first"\nenabled = true\nsource = "dropbox:Camera Uploads"\n'
        'destination = "/photos"\n[[chains]]\nname = "second"\n',
        encoding="utf-8",
    )

    assert command(path, "list-chains").stdout == "first\tenabled\nsecond\tdisabled\n"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('chains = "wrong"', "array of tables"),
        ("chains = [1]", "must be a table"),
        ("chain = []", "Unknown configuration keys"),
        ('[[chains]]\nname = "one"\nenabeld = true', "unknown keys"),
        ('[[chains]]\nname = "one"\n[[chains]]\nname = "one"', "Duplicate chain name"),
        ('[[chains]]\nname = ""', "nonempty name"),
        ('[[chains]]\nname = " one "', "surrounding whitespace"),
        ("[[chains]]\nname = 42", "nonempty name"),
        ("[[chains]]", "nonempty name"),
        ('[[chains]]\nname = "one"\nenabled = "false"', "must be a boolean"),
        ('[[chains]]\nname = "one"\nenabled = 1', "must be a boolean"),
        ("[[chains]", "Cannot load"),
    ],
)
def test_reject_invalid_config(tmp_path: Path, content: str, message: str) -> None:
    path = tmp_path / "config.toml"
    path.write_text(content, encoding="utf-8")

    rejected(path, message)


def test_empty_inventory(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("chains = []\n", encoding="utf-8")

    assert command(path, "list-chains").stdout == ""


def test_missing_file(tmp_path: Path) -> None:
    rejected(tmp_path / "missing.toml", "Cannot load")


def test_invalid_encoding(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_bytes(b"\xff")

    rejected(path, "Cannot load")


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ('source = "relative"', "named rclone remote"),
        ('source = "dropbox:a/../b"', "relative path"),
        ('source = "dropbox:a//b"', "relative path"),
        ('source = "dropbox:a/"', "relative path"),
        ('source = "dropbox:a/./b"', "relative path"),
        ("source = 42", "nonempty"),
        ('source = ""', "nonempty"),
        ('destination = "relative"', "absolute local"),
        ("destination = false", "nonempty"),
        ('destination = ""', "nonempty"),
        ('subdirectory = "/outside"', "relative path"),
        ('subdirectory = "../outside"', "relative path"),
        ('subdirectory = "a/../outside"', "relative path"),
        ('subdirectory = "a//b"', "relative path"),
        ('subdirectory = "C:/outside"', "relative path"),
        ("subdirectory = 'a\\b'", "relative path"),
        ('subdirectory = ""', "nonempty"),
        ("subdirectory = []", "nonempty"),
        ('recursive = "true"', "boolean"),
        ("recursive = 1", "boolean"),
        ('date_source = "upload"', "date_source"),
        ("date_source = []", "date_source"),
        ("date_source = 1", "date_source"),
        ('name = "line\\nfeed"', "control characters"),
    ],
)
def test_copy_settings_are_validated(tmp_path: Path, field: str, message: str) -> None:
    path = tmp_path / "config.toml"
    base = "[[chains]]\n" + ("" if field.startswith("name =") else 'name = "test"\n')
    path.write_text(base + field, encoding="utf-8")
    rejected(path, message)


@pytest.mark.parametrize("settings", ["", 'source = "dropbox:"', 'destination = "/photos"'])
def test_enabled_chain_requires_source_and_destination(tmp_path: Path, settings: str) -> None:
    path = tmp_path / "config.toml"
    path.write_text('[[chains]]\nname = "test"\nenabled = true\n' + settings)
    rejected(path, "require source and destination")


def test_root_source_and_unicode_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    dest = tmp_path / "Фото"
    dest.mkdir()
    path = tmp_path / "config.toml"
    path.write_text(
        '[[chains]]\nname = "test"\nenabled = true\nsource = "dropbox:"\n'
        f'destination = "{dest}"\nsubdirectory = "Камера/__raw__"\n'
        'recursive = false\ndate_source = "modified"',
        encoding="utf-8",
    )
    transport.listing([listed("имя", "image", "2024-06-05T05:34:12Z")])
    transport.queue("copy", writes={"имя": "image"})
    command(path, "run", "test")
    assert transport.calls[0][0] == ["lsjson", "--files-only", "--hash", "--", "dropbox:"]
    assert (dest / "2024/Камера/__raw__/имя").read_text() == "image"


@pytest.mark.parametrize("configured", [None, "private/token.json", "/private/token.json"])
def test_login__resolves_rclone_configuration_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, configured: str | None
) -> None:
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    folder = tmp_path / "config-dir"
    folder.mkdir()
    path = folder / "settings.toml"
    path.write_text(f'[rclone]\nconfig_file = "{configured}"' if configured else "")
    transport.queue("config")
    command(path, "login")
    expected = ["--config", str(folder / configured)] if configured else []
    assert transport.calls == [([*expected, "config"], None)]


@pytest.mark.parametrize(
    "content",
    [
        'rclone = "wrong"',
        "[rclone]\nconfig_file = 42",
        '[rclone]\nconfig_file = ""',
        '[rclone]\nrefresh_token = "secret"',
    ],
)
def test_invalid_rclone_settings(tmp_path: Path, content: str) -> None:
    path = tmp_path / "config.toml"
    path.write_text(content)
    rejected(path, "rclone|config_file")


def test_committed_example_is_valid_and_disabled() -> None:
    rows = command(
        Path(__file__).parents[1] / "config.example.toml", "list-chains"
    ).stdout.splitlines()
    assert rows
    assert all(row.endswith("\tdisabled") for row in rows)


def test_old_dropbox_settings_have_migration_message(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text("[dropbox]\n")
    rejected(path, r"Replace \[dropbox\]")


@pytest.mark.parametrize(
    ("source", "settings", "match"),
    [
        ("cloud:folder", 'sort_by_month = "yes"', "sort_by_month must be a boolean"),
        ("cloud:folder", 'sort_by_month = true\nsubdirectory = "other"', "ends? in|to end in"),
        ("cloud:folder", "delete = true", "delete must be a table"),
        ("cloud:folder", 'delete = {source = "true"}', "delete.source"),
        ("cloud:folder", "delete = {wrong = true}", "delete.wrong"),
        ("cloud:", "delete = {source = true}", "requires a named folder"),
        ("cloud:/.photo-keeper-cleanup/abc", "", "reserved cleanup holding area"),
    ],
)
def test_month_and_cleanup_settings_validation(
    tmp_path: Path, source: str, settings: str, match: str
) -> None:
    config = tmp_path / "config.toml"
    config.write_text(f'[[chains]]\nname = "phone"\nsource = "{source}"\n{settings}')
    rejected(config, match)


def test_each_step_needs_explicit_deletion_permission(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    config.write_text(
        '[[chains]]\nname = "phone"\nsource = "cloud:folder"\nsort_by_month = true\n'
        "[chains.delete]\nraw = true\narchive = true\n"
    )
    # The per-step deletion policy and the expansion order are also proved in Config.Legacy.
    assert command(config, "check-config").stdout == "Configuration valid: 1 chain(s).\n"
