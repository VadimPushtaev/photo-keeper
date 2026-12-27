import runpy
import sys
from unittest.mock import Mock

import pytest

from photo_keeper._library import library
from photo_keeper.cli import main


def test_run_cli__only_application_export() -> None:
    assert [function.exportName for function in library.registry.funcs] == ["run_cli"]
    assert library.registry.types == ()


def test_main__interruption_at_the_native_boundary(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(library, "run_cli", Mock(side_effect=KeyboardInterrupt))
    assert main(["list-chains"]) == 130
    assert "Interrupted." in caplog.text


def test_main__python_module_reads_argv(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["photo-keeper", "--help"])
    with pytest.raises(SystemExit) as exit_code:
        runpy.run_module("photo_keeper.__main__", run_name="__main__")
    assert exit_code.value.code == 0
    assert "list-chains" in capsys.readouterr().out
