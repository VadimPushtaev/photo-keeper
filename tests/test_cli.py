import hashlib
import os
import pwd
import signal
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from photo_keeper.cli import main
from tests.scripted_rclone import ScriptedRclone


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


def test_list_chains(config_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--config", str(config_path), "list-chains"]) == 0
    assert capsys.readouterr().out == "first\tenabled\nsecond\tdisabled\n"


@pytest.mark.parametrize("name", ["second", "missing"])
def test_unknown_and_disabled_chains_do_not_run_rclone(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setenv("PATH", "")
    assert main(["--config", str(config_path), "run", name]) == 2


def test_bad_config_returns_error(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    assert main(["--config", str(tmp_path / "absent.toml"), "check-config"]) == 2
    assert "Cannot load" in caplog.text


@pytest.mark.parametrize("custom", [True, False])
def test_login__forwards_rclone_configuration(
    *, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, custom: bool
) -> None:
    transport = ScriptedRclone(tmp_path=tmp_path, monkeypatch=monkeypatch)
    transport.queue("config")
    config = tmp_path / "config.toml"
    if custom:
        config.write_text('[rclone]\nconfig_file = "secrets/rclone.conf"')
    assert main(["--config", str(config), "login"]) == 0
    expected = ["--config", str(tmp_path / "secrets/rclone.conf")] if custom else []
    assert transport.calls == [([*expected, "config"], None)]


def test_main__dry_run_copy_and_rerun(
    config_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    transport = ScriptedRclone(tmp_path=config_path.parent, monkeypatch=monkeypatch)
    args = ["--config", str(config_path), "run", "first"]
    data = b"photo contents"
    listing = [
        {
            "Path": "photo.jpg",
            "Size": len(data),
            "ModTime": "2025-01-03T00:00:00Z",
            "Hashes": {"sha256": hashlib.sha256(data).hexdigest()},
        }
    ]
    transport.listing(listing)
    assert main([*args, "--dry-run"]) == 0
    assert "planned=1" in capsys.readouterr().out
    target = config_path.parent / "2025/__raw__/photo.jpg"
    assert not target.exists()
    transport.listing(listing)
    transport.queue("copy", writes={"photo.jpg": "photo contents"})
    assert main(args) == 0
    assert target.read_bytes() == data
    assert "copied=1" in capsys.readouterr().out
    transport.listing(listing)
    assert main(args) == 0
    assert "unchanged=1" in capsys.readouterr().out
    assert [args[0] for args, _ in transport.calls].count("copy") == 1


def test_main__interruption_releases_active_run(
    config_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    marker = config_path.parent / "listing-started"
    executable = config_path.parent / "rclone"
    executable.write_text(
        f"#!{sys.executable}\nfrom pathlib import Path\nimport time\n"
        f"Path({str(marker)!r}).touch()\ntime.sleep(30)\n"
    )
    executable.chmod(0o700)
    monkeypatch.setenv("PATH", str(config_path.parent) + os.pathsep + os.environ["PATH"])
    argv: list[str | Path] = [
        Path(sys.executable).with_name("photo-keeper"),
        "--config",
        config_path,
        "run",
        "first",
    ]
    with subprocess.Popen(  # noqa: S603 -- Interrupt our own CLI and transport fixture.
        argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True
    ) as process:
        try:
            deadline = time.monotonic() + 8
            while not marker.exists() and process.poll() is None and time.monotonic() < deadline:
                time.sleep(0.02)
            assert marker.exists()
            os.killpg(process.pid, signal.SIGINT)
            _, stderr = process.communicate(timeout=8)
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
    assert process.returncode == 130
    assert b"Interrupted." in stderr
    registry = config_path.parent / ".local/state/photo-keeper/locks"
    assert list(registry.glob(".photo-keeper-run-*")) == []


@pytest.mark.parametrize(
    ("argv", "status"), [(["--help"], 0), (["run", "--help"], 0), (["run"], 2)]
)
def test_main__installed_argument_parser(argv: list[str], status: int) -> None:
    cli = Path(sys.executable).with_name("photo-keeper")
    result = subprocess.run([cli, *argv], capture_output=True, check=False)  # noqa: S603
    assert result.returncode == status
    assert b"usage: photo-keeper" in result.stdout + result.stderr
