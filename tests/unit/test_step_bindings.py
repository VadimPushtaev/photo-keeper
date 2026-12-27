import inspect
import pickle
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import override
from zoneinfo import ZoneInfo

import pytest

from photo_keeper.bindings.library import library
from photo_keeper.bindings.records import keyword_record
from photo_keeper.bindings.timestamps import host_time
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout
from tests.listed_file import RemoteFile
from tests.listing_helpers import preview


def test_keyword_record__reflects_field_order_and_keyword_only_signature() -> None:
    record = keyword_record("StepConfig", module=__name__, types={})
    assert tuple(inspect.signature(record).parameters)[:3] == ("kind", "source", "destination")
    assert all(p.kind is p.KEYWORD_ONLY for p in inspect.signature(record).parameters.values())


def test_keyword_record__rejects_unknown_type() -> None:
    with pytest.raises(TypeError, match="Missing Lean structure"):
        keyword_record("Unknown", module=__name__, types={})


def test_host_time__retains_fractional_offset_and_microsecond_precision() -> None:
    zone = timezone(timedelta(seconds=4, microseconds=3))
    last = datetime.max.replace(tzinfo=zone)
    ticks, (zone_id, offset) = host_time(last)
    assert ticks == host_time(last - timedelta(microseconds=1))[0] + 1
    assert zone_id == id(zone)
    assert offset == 4_000_003


def test_remote_file_is_private_to_lean() -> None:
    assert library.registry.find_type("PhotoKeeper.RemoteFile") is None


def test__options__preserves_kind_bytes_and_route_count() -> None:
    dest = Layout(Path("/archive"))
    step = StepConfig(
        kind="sort\x00extra", source="previous", destination=dest, routes=(("x", dest),)
    )
    assert step._options.kind == b"sort\x00extra"
    assert step._options.route_count == 1
    assert step.kind == "sort\x00extra"
    assert replace(step, kind="\udcff").kind == "\udcff"


def test_outputs__returns_the_original_layouts_including_duplicates() -> None:
    dest = Layout(Path("/archive"))
    nested = Layout(Path("/archive/{year}"), base=dest.path)
    step = StepConfig(
        kind="sort", source=dest, destination=dest, routes=(("x", nested), ("x", nested))
    )
    first, second, third = step.outputs
    assert first is dest
    assert second is nested
    assert third is nested
    assert step.kind == "organize"
    assert pickle.loads(pickle.dumps(step)) == step  # noqa: S301 -- local dataclass round trip.


@pytest.fixture
def copy_step() -> StepConfig:
    return StepConfig(kind="copy", source="cloud:inbox", destination=Layout(Path("/archive")))


def test__options__converts_each_endpoint_without_normalizing_its_timezone(
    copy_step: StepConfig,
) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stop = start + timedelta(days=1)
    step = replace(copy_step, window=(start, stop))
    assert step._options.bounds == (host_time(start), host_time(stop))


def test_remote_plan__treats_a_naive_remote_timestamp_as_utc(copy_step: StepConfig) -> None:
    stamp = datetime.fromisoformat("2025-01-01T04:00:00.000001")
    start = stamp.replace(tzinfo=UTC)
    step = replace(copy_step, window=(start, start + timedelta(microseconds=1)))
    entry = RemoteFile(path=Path("a"), size=-1, modified=stamp, checksum=None)
    assert preview(step, [entry]) == [b"a"]


def test_remote_plan__preserves_duplicates_and_same_zone_fold_in_a_worker(
    copy_step: StepConfig,
) -> None:
    zone = ZoneInfo("America/New_York")
    start = datetime(2025, 11, 2, 1, 30, tzinfo=zone, fold=0)
    step = replace(copy_step, window=(start, start + timedelta(minutes=5)))
    entry = RemoteFile(path=Path("a"), size=-1, modified=start.replace(fold=1), checksum=None)
    other = replace(entry, modified=start.replace(fold=1).astimezone(UTC))
    missing = replace(entry, modified=None)
    with ThreadPoolExecutor(max_workers=1) as pool:
        selected = pool.submit(preview, step, [missing, entry, other, entry]).result()
    assert selected == [b"a", b"a"]


def test_remote_plan__distinguishes_adjacent_microseconds_near_datetime_max(
    copy_step: StepConfig,
) -> None:
    stop = datetime.max.replace(tzinfo=UTC)
    start = stop - timedelta(microseconds=1)
    step = replace(copy_step, window=(start, stop))
    entry = RemoteFile(path=Path("a"), size=1, modified=start, checksum=None)
    assert preview(step, [entry, replace(entry, modified=stop)]) == [b"a"]


def test___post_init____rejects_invalid_window_bounds(copy_step: StepConfig) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    with pytest.raises(ConfigError, match="UTC offsets"):
        replace(copy_step, window=(start, start.replace(tzinfo=None)))
    with pytest.raises(ConfigError, match="must precede"):
        replace(copy_step, window=(start, start))


@pytest.mark.parametrize(
    "bounds",
    [
        (),
        (datetime(2026, 1, 1, tzinfo=UTC),),
        (datetime(2026, 1, 1, tzinfo=UTC),) * 3,
        ("2026-01-01", "2026-01-02"),
        [datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC)],
    ],
    ids=["empty", "missing-end", "extra-bound", "strings", "mutable-list"],
)
def test___post_init____rejects_malformed_window(copy_step: StepConfig, bounds: object) -> None:
    with pytest.raises(ConfigError, match="window must be a tuple of two datetimes"):
        replace(copy_step, window=bounds)  # type: ignore[arg-type]  # Untyped callers.


def test_remote_plan__without_window_visits_every_row_in_order(copy_step: StepConfig) -> None:
    undated = RemoteFile(path=Path("a"), size=0, modified=None, checksum=None)
    dated = replace(undated, path=Path("b"), modified=datetime(2026, 1, 1, tzinfo=UTC))
    assert preview(copy_step, [undated, dated, undated]) == [b"a", b"b", b"a"]


def test_remote_plan__rejects_an_incomparable_listing_time(copy_step: StepConfig) -> None:
    class NoOffset(tzinfo):
        @override
        def utcoffset(self, dt: datetime | None) -> None:
            return None

        @override
        def dst(self, dt: datetime | None) -> None:
            return None

        @override
        def tzname(self, dt: datetime | None) -> str:
            return "floating"

    start = datetime(2026, 1, 1, tzinfo=UTC)
    step = replace(copy_step, window=(start, start + timedelta(days=1)))
    entry = RemoteFile(
        path=Path("floating"), size=1, modified=start.replace(tzinfo=NoOffset()), checksum=None
    )
    with pytest.raises(TypeError, match="offset-naive and offset-aware"):
        preview(step, [entry])


def test_remote_plan__window_is_private_to_lean(copy_step: StepConfig) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    step = replace(copy_step, window=(start, start + timedelta(days=1)))
    assert preview(step, []) == []
    assert library.registry.find_type("PhotoKeeper.ModifiedWindow") is None
    for export in ("make_window_bounds", "window_includes", "window_select"):
        assert not hasattr(library, export)
