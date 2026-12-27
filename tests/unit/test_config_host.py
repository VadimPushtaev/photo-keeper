import json
from datetime import UTC, date, datetime
from pathlib import Path

from photo_keeper._config_host import (
    read_document,
    syntax,
)


def test_syntax__preserves_order_and_datetime_types() -> None:
    assert syntax({"b": [1], "a": True}) == {"items": [["b", [1]], ["a", True]]}
    assert syntax(date(2024, 1, 1)) is None
    assert syntax(float("nan")) is None
    assert "timestamp" in str(syntax(datetime(2024, 1, 1, tzinfo=UTC)))


def test_read_document__keeps_tomllib_diagnostics(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('a = "value"')
    assert json.loads(read_document(bytes(path))) == {"items": [["a", "value"]]}
    path.write_text("invalid = 2025-01-01T23:59:60Z")
    assert "line 1" in json.loads(read_document(bytes(path)))
