import json
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

from photo_keeper._config_host import (
    read_document,
    syntax,
)


def test_syntax__preserves_order_and_datetime_types() -> None:
    assert syntax({"b": [1], "a": True}) == {"items": [["b", [{"number": "1"}]], ["a", True]]}
    assert syntax(date(2024, 1, 1)) is None
    assert syntax(float("nan")) is None
    wall = (date(2024, 1, 1).toordinal() * 86400) * 1000000
    assert syntax(datetime(2024, 1, 1, tzinfo=UTC)) == {"timestamp": [wall, [86400000002, 0]]}
    east = timezone(timedelta(microseconds=12345))
    assert syntax(datetime(2024, 1, 1, microsecond=9, tzinfo=east)) == {
        "timestamp": [wall + 9, [86400012347, 12345]]
    }
    assert syntax(datetime(2024, 1, 1)) == {"timestamp": [wall, [0, None]]}  # noqa: DTZ001
    assert syntax(1.0) == {"number": "1.0"}


def test_read_document__keeps_tomllib_diagnostics(tmp_path: Path) -> None:
    path = tmp_path / "config.toml"
    path.write_text('a = "value"')
    assert json.loads(read_document(bytes(path))) == {"items": [["a", "value"]]}
    path.write_text("invalid = 2025-01-01T23:59:60Z")
    assert "line 1" in json.loads(read_document(bytes(path)))
