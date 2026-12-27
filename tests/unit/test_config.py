from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_loader import ConfigLoader
from photo_keeper.config.config_values import ConfigValues, TomlValue
from photo_keeper.config.deletion_config import DeletionConfig
from photo_keeper.config.step_config import StepConfig
from photo_keeper.config.step_parser import StepParser
from photo_keeper.layout import Layout
from tests.fake_rclone import FakeRclone
from tests.listing_helpers import preview


def test__deletion_settings() -> None:
    assert ConfigLoader._deletion_settings(value={"raw": True}, label="phone") == DeletionConfig(
        source=False, raw=True, archive=False
    )


def test_text__rejects_surrounding_whitespace() -> None:
    with pytest.raises(ConfigError, match=r"name.*surrounding whitespace"):
        ConfigValues.text(value=" phone", label="name")


@pytest.mark.parametrize("value", ["folder/../other", "/absolute", "folder//other"])
def test_relative_path__rejects_unsafe_components(value: str) -> None:
    with pytest.raises(ConfigError, match=r"output.*relative path"):
        ConfigValues.relative_path(value=value, label="output")


def test_remote_source__recognizes_reserved_cleanup_folder_case_insensitively() -> None:
    assert ConfigValues.remote_source(value="cloud:/Camera Uploads", label="source") == (
        "cloud:/Camera Uploads"
    )
    with pytest.raises(ConfigError, match="reserved cleanup"):
        ConfigValues.remote_source(value="cloud:/.PHOTO-KEEPER-CLEANUP/photos", label="source")


@pytest.fixture
def bounds() -> tuple[datetime, datetime]:
    return (
        datetime(2025, 1, 1, tzinfo=UTC),
        datetime(2025, 2, 1, tzinfo=UTC),
    )


@pytest.mark.parametrize(
    ("stamp", "expected"),
    [
        ("2024-12-31T23:59:59Z", False),
        ("2025-01-01T02:00:00+02:00", True),
        ("2025-01-31T23:59:59", True),
        ("2025-02-01T02:00:00+02:00", False),
    ],
)
def test_remote_plan__half_open_interval(
    *, bounds: tuple[datetime, datetime], stamp: str, expected: bool, remote: FakeRclone
) -> None:
    step = StepConfig(
        kind="copy", source="cloud:in", destination=Layout(Path("/archive")), window=bounds
    )
    entry = remote.add(path="photo.jpg", modified=datetime.fromisoformat(stamp))
    assert preview(step, [entry]) == ([b"photo.jpg"] if expected else [])


def test_remote_plan__preserves_order_and_skips_missing_timestamps(
    bounds: tuple[datetime, datetime], remote: FakeRclone
) -> None:
    step = StepConfig(
        kind="copy", source="cloud:in", destination=Layout(Path("/archive")), window=bounds
    )
    start, stop = bounds
    last = remote.add(path="last.jpg", modified=stop - timedelta(seconds=1))
    missing = remote.add(path="missing.jpg", modified=None)
    first = remote.add(path="first.jpg", modified=start)
    outside = remote.add(path="outside.jpg", modified=stop)
    assert preview(step, [last, missing, first, outside]) == [b"last.jpg", b"first.jpg"]


def test_parse__previous_requires_an_earlier_step(tmp_path: Path) -> None:
    step: dict[str, TomlValue] = {"type": "organize", "from": "previous", "to": str(tmp_path)}
    with pytest.raises(ConfigError, match=r"phone step 1.*previous"):
        StepParser.parse(value=[step], chain_label="phone")


def test__layout__rejects_repeated_placeholder(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match=r"output.*placeholder"):
        StepParser._layout(value=str(tmp_path / "{year}/{year}"), label="output")


def test__window_bounds(bounds: tuple[datetime, datetime]) -> None:
    table: dict[str, TomlValue] = {"modified_from": bounds[0], "modified_before": bounds[1]}
    assert StepParser._window_bounds(value=table, label="phone") == bounds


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


def test__rclone_config__resolves_relative_to_config_file(tmp_path: Path) -> None:
    config = tmp_path / "settings/photo.toml"
    assert (
        ConfigLoader._rclone_config(rclone={"config_file": "rclone.conf"}, config_path=config)
        == tmp_path / "settings/rclone.conf"
    )


def test__chain__rejects_duplicate_name() -> None:
    with pytest.raises(ConfigError, match="Duplicate chain name: 'phone'"):
        ConfigLoader._chain(raw_chain={"name": "phone"}, label="Chain #2", names={"phone"})


def test__legacy_chain__reads_source_and_deletion_flags(tmp_path: Path) -> None:
    chain = ConfigLoader._legacy_chain(
        raw_chain={"source": "cloud:DCIM", "destination": str(tmp_path), "delete": {"raw": True}},
        name="phone",
        enabled=True,
        label="Chain #1",
    )
    assert chain.source == "cloud:DCIM"
    assert chain.destination == tmp_path
    assert chain.delete == DeletionConfig(raw=True)


def test__destination__rejects_relative_folder() -> None:
    with pytest.raises(ConfigError, match="phone destination must be an absolute local path"):
        ConfigLoader._destination(value="archive", label="phone")


def test__step__parses_remote_copy(tmp_path: Path) -> None:
    step = StepParser._step(
        table={"type": "copy", "from": {"rclone": "cloud:DCIM"}, "to": str(tmp_path / "{year}")},
        label="phone step 1",
        has_previous=False,
    )
    assert step.source == "cloud:DCIM"
    assert step.destination.root == tmp_path
    assert step.destination.fields == {"{year}"}


def test__source__resolves_previous_only_after_first_step() -> None:
    assert (
        StepParser._source(
            source_value="previous", kind="organize", has_previous=True, label="phone step 2"
        )
        == "previous"
    )
    with pytest.raises(ConfigError, match="after step 1"):
        StepParser._source(
            source_value="previous", kind="organize", has_previous=False, label="phone step 1"
        )


def test__routes__relative_route_inherits_destination_root(tmp_path: Path) -> None:
    destination = Layout(tmp_path / "{year}/album")
    ((route, layout),) = StepParser._routes(
        routes_value={"video": "clips"}, kind="organize", destination=destination, label="phone"
    )
    assert route == "video"
    assert layout.path == destination.path / "clips"
    assert layout.root == tmp_path


def test__request_rate__accepts_fractional_rate_only_for_remote_sources() -> None:
    assert (
        StepParser._request_rate(request_rate=0.25, remote_source="cloud:DCIM", label="phone")
        == 0.25
    )
    with pytest.raises(ConfigError, match=r"requires a copy step with from\.rclone"):
        StepParser._request_rate(request_rate=0.25, remote_source=None, label="phone")
