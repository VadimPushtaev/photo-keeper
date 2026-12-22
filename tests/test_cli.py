import pwd
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper import command_line
from photo_keeper.chain.runner import ChainRunner
from photo_keeper.cli import main
from photo_keeper.command_args import CommandArgs
from photo_keeper.command_line import CommandLine
from photo_keeper.errors import KeeperError
from tests.fake_rclone import FakeRclone


@pytest.fixture
def config_path(tmp_path: Path) -> Path:
    path = tmp_path / "config.toml"
    path.write_text(
        '[[chains]]\nname = "first"\nenabled = true\nsource = "dropbox:Camera Uploads"\n'
        f'destination = "{tmp_path.as_posix()}"\ndate_source = "modified"\n'
        '[[chains]]\nname = "second"\n',
        encoding="utf-8",
    )
    return path


def test_main__check_config(config_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--config", str(config_path), "check-config"]) == 0
    assert "Configuration valid: 2 chain(s)." in capsys.readouterr().out


@pytest.mark.parametrize(
    "case",
    [
        ("/in/nested", 'from = { local = "~missing/in" }\nto = "/out"', "step 1 output overlaps"),
        ("/staged", 'from = { local = "~missing/in" }\nto = "/out"', "step 2 from.local"),
        ("/staged", 'from = "previous"\nto = "~missing/out"', "step 2 to"),
        (
            "/staged",
            'from = "previous"\nto = "/out"\nroutes = { video = "~missing/videos" }',
            "step 2 routes.video",
        ),
    ],
    ids=["earlier-overlap", "source", "destination", "route"],
)
def test_main__check_config_reports_first_error_when_home_is_unknown(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    case: tuple[str, str, str],
) -> None:
    first_output, second_step, diagnostic = case
    monkeypatch.setattr(pwd, "getpwnam", Mock(side_effect=KeyError("missing")))
    config = tmp_path / "chain.toml"
    config.write_text(
        '[[chains]]\nname = "photos"\n'
        '[[chains.steps]]\ntype = "copy"\nfrom = { local = "/in" }\n'
        f'to = "{first_output}"\n'
        '[[chains.steps]]\ntype = "organize"\n'
        f"{second_step}\n",
        encoding="utf-8",
    )
    assert main(["--config", str(config), "check-config"]) == 2
    assert diagnostic in caplog.text


class TestCommandLine:
    def test_init(self) -> None:
        args = CommandLine().parser.parse_args(["run", "phone", "--dry-run"])
        assert vars(args) == {
            "command": "run",
            "chain": "phone",
            "dry_run": True,
            "config": Path("config.toml"),
        }

    def test_run__invalid_config(self, tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
        missing = tmp_path / "missing.toml"
        assert CommandLine().run(["--config", str(missing), "check-config"]) == 2
        assert str(missing) in caplog.text

    def test__execute__list_chains(
        self, config_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert CommandLine._execute(CommandArgs(command="list-chains", config=config_path)) == 0
        assert capsys.readouterr().out == "first\tenabled\nsecond\tdisabled\n"


def test_list_chains(config_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--config", str(config_path), "list-chains"]) == 0
    assert capsys.readouterr().out == "first\tenabled\nsecond\tdisabled\n"


@pytest.mark.parametrize("name", ["second", "missing"])
def test_unknown_and_disabled_chains_do_not_create_a_cloud_client(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    rclone = Mock()
    monkeypatch.setattr(command_line, "Rclone", rclone)
    assert main(["--config", str(config_path), "run", name]) == 2
    rclone.assert_not_called()


def test_bad_config_returns_error(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    assert main(["--config", str(tmp_path / "absent.toml"), "check-config"]) == 2
    assert "Cannot load" in caplog.text


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (KeeperError("cloud error"), 1),
        (PermissionError("access denied"), 1),
        (KeyboardInterrupt(), 130),
    ],
)
def test_runtime_failures_return_exit_codes(
    config_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    error: BaseException,
    code: int,
) -> None:
    monkeypatch.setattr(ChainRunner, "run", Mock(side_effect=error))
    assert main(["--config", str(config_path), "run", "first"]) == code
    assert "Traceback" not in caplog.text


def test_login_uses_default_rclone_config_if_photo_keeper_config_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rclone = Mock()
    monkeypatch.setattr(command_line, "Rclone", rclone)
    assert main(["--config", str(tmp_path / "absent.toml"), "login"]) == 0
    rclone.assert_called_once_with(config_file=None)
    rclone.return_value.configure.assert_called_once_with()


def test_login_uses_custom_rclone_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rclone = Mock()
    monkeypatch.setattr(command_line, "Rclone", rclone)
    config = tmp_path / "config.toml"
    config.write_text('[rclone]\nconfig_file = "secrets/rclone.conf"')
    assert main(["--config", str(config), "login"]) == 0
    rclone.assert_called_once_with(config_file=tmp_path / "secrets/rclone.conf")
    rclone.return_value.configure.assert_called_once_with()


def test_cli_dry_run_copy_and_rerun(
    config_path: Path,
    remote: FakeRclone,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    remote.add()
    monkeypatch.setattr(command_line, "Rclone", Mock(return_value=remote))
    args = ["--config", str(config_path), "run", "first"]
    assert main([*args, "--dry-run"]) == 0
    assert "planned=1" in capsys.readouterr().out
    target = config_path.parent / "2025/__raw__/photo.jpg"
    assert not target.exists()
    assert main(args) == 0
    assert target.read_bytes() == b"photo contents"
    assert "copied=1" in capsys.readouterr().out
    assert main(args) == 0
    assert "unchanged=1" in capsys.readouterr().out
    assert len(remote.downloads) == 1


def test_cli_reports_failed_file_count(
    config_path: Path,
    remote: FakeRclone,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    remote.add(size=1)
    monkeypatch.setattr(command_line, "Rclone", Mock(return_value=remote))
    assert main(["--config", str(config_path), "run", "first"]) == 1
    assert "failed=1" in capsys.readouterr().out
