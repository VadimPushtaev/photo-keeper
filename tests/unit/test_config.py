from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_loader import ConfigLoader
from photo_keeper.config.config_values import ConfigValues, TomlValue
from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.config.modified_window import ModifiedWindow
from photo_keeper.config.step_config import StepConfig
from photo_keeper.config.step_parser import StepParser
from photo_keeper.layout import Layout
from tests.fake_rclone import FakeRclone


def test__deletion_settings() -> None:
    assert ConfigLoader._deletion_settings(value={"raw": True}, label="phone") == DeletionConfig(
        source=False, raw=True, archive=False
    )


def test_text__rejects_surrounding_whitespace() -> None:
    with pytest.raises(ConfigError, match="name.*surrounding whitespace"):
        ConfigValues.text(value=" phone", label="name")


@pytest.mark.parametrize("value", ["folder/../other", "/absolute", "folder//other"])
def test_relative_path__rejects_unsafe_components(value: str) -> None:
    with pytest.raises(ConfigError, match="output.*relative path"):
        ConfigValues.relative_path(value=value, label="output")


def test_remote_source__recognizes_reserved_cleanup_folder_case_insensitively() -> None:
    assert ConfigValues.remote_source(value="cloud:/Camera Uploads", label="source") == (
        "cloud:/Camera Uploads"
    )
    with pytest.raises(ConfigError, match="reserved cleanup"):
        ConfigValues.remote_source(value="cloud:/.PHOTO-KEEPER-CLEANUP/photos", label="source")


@pytest.fixture
def window() -> ModifiedWindow:
    return ModifiedWindow(
        modified_from=datetime(2025, 1, 1, tzinfo=UTC),
        modified_before=datetime(2025, 2, 1, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    "stamp,expected",
    [
        ("2024-12-31T23:59:59Z", False),
        ("2025-01-01T02:00:00+02:00", True),
        ("2025-01-31T23:59:59", True),
        ("2025-02-01T02:00:00+02:00", False),
    ],
)
def test__includes__half_open_interval(window: ModifiedWindow, stamp: str, expected: bool) -> None:
    assert window._includes(datetime.fromisoformat(stamp)) is expected


def test_select__preserves_order_and_skips_missing_timestamps(
    window: ModifiedWindow, remote: FakeRclone
) -> None:
    last = remote.add(path="last.jpg", modified=window.modified_before - timedelta(seconds=1))
    missing = remote.add(path="missing.jpg", modified=None)
    first = remote.add(path="first.jpg", modified=window.modified_from)
    outside = remote.add(path="outside.jpg", modified=window.modified_before)
    assert window.select([last, missing, first, outside]) == [last, first]


def test_parse__previous_requires_an_earlier_step(tmp_path: Path) -> None:
    step: dict[str, TomlValue] = {"type": "organize", "from": "previous", "to": str(tmp_path)}
    with pytest.raises(ConfigError, match="phone step 1.*previous"):
        StepParser.parse(value=[step], chain_label="phone")


def test__layout__rejects_repeated_placeholder(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="output.*placeholder"):
        StepParser._layout(value=str(tmp_path / "{year}/{year}"), label="output")


def test__modified_window(window: ModifiedWindow) -> None:
    bounds: dict[str, TomlValue] = {
        "modified_from": window.modified_from,
        "modified_before": window.modified_before,
    }
    assert StepParser._modified_window(value=bounds, label="phone") == window


def test___post_init__() -> None:
    step = StepConfig(kind="sort", source="previous", destination=Layout(Path("/archive")))
    assert step.kind == "organize"


def test_outputs__includes_default_and_routes_in_order() -> None:
    default, video, png = (Layout(Path("/archive") / name) for name in ("default", "video", "png"))
    step = StepConfig(
        kind="organize",
        source="previous",
        destination=default,
        routes=(("video", video), ("png", png)),
    )
    assert step.outputs == (default, video, png)
