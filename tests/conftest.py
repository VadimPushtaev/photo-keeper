from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolate_chain_locks(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
