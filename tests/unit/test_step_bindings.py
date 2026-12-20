import inspect
import pickle
from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError, fields, replace
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import get_type_hints
from unittest.mock import Mock
from zoneinfo import ZoneInfo

import pytest

from photo_keeper.bindings.records import keyword_record
from photo_keeper.bindings.timestamps import host_time
from photo_keeper.config.modified_window import ModifiedWindow
from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout
from photo_keeper.remote.remote_file import RemoteFile


def test_keyword_record__reflects_field_order_and_keyword_only_signature() -> None:
    record = keyword_record("RemoteFile", module=__name__, types={"path": Path})
    assert tuple(inspect.signature(record).parameters) == ("path", "size", "modified", "checksum")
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


def test_init__remote_file_preserves_python_values_and_required_fields() -> None:
    path = Path("album/photo_\udcff.jpg")
    stamp = datetime(1970, 1, 1, tzinfo=UTC)
    entry = RemoteFile(path=path, size=1 << 80, modified=stamp, checksum=("sha256", "abc"))
    assert [f.name for f in fields(entry)] == ["path", "size", "modified", "checksum"]
    assert entry.path is path
    assert entry.modified is stamp
    assert replace(entry, size=-1).size == -1
    assert pickle.loads(pickle.dumps(entry)) == entry  # noqa: S301 -- local dataclass round trip.
    assert get_type_hints(RemoteFile)["modified"] == datetime | None
    assert all(p.default is p.empty for p in inspect.signature(RemoteFile).parameters.values())
    with pytest.raises(FrozenInstanceError, match="cannot assign"):
        entry.size = 0  # type: ignore[misc]  # Exercise the generated frozen constructor.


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


def test__bounds__converts_each_endpoint_without_normalizing_its_timezone() -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    stop = start + timedelta(days=1)
    window = ModifiedWindow(modified_from=start, modified_before=stop)
    assert window._bounds.start == host_time(start)
    assert window._bounds.stop == host_time(stop)


def test__includes__treats_a_naive_remote_timestamp_as_utc() -> None:
    stamp = datetime.fromisoformat("2025-01-01T04:00:00.000001")
    start = stamp.replace(tzinfo=UTC)
    window = ModifiedWindow(modified_from=start, modified_before=start + timedelta(microseconds=1))
    assert window._includes(stamp)


def test_select__preserves_identity_duplicates_and_same_zone_fold_in_a_worker() -> None:
    zone = ZoneInfo("America/New_York")
    start = datetime(2025, 11, 2, 1, 30, tzinfo=zone, fold=0)
    window = ModifiedWindow(modified_from=start, modified_before=start + timedelta(minutes=5))
    entry = RemoteFile(path=Path("a"), size=-1, modified=start.replace(fold=1), checksum=None)
    other = replace(entry, modified=start.replace(fold=1).astimezone(UTC))
    missing = replace(entry, modified=None)
    with ThreadPoolExecutor(max_workers=1) as pool:
        selected = pool.submit(window.select, [missing, entry, other, entry]).result()
    first, second = selected
    assert first is entry
    assert second is entry


def test__includes__distinguishes_adjacent_microseconds_near_datetime_max() -> None:
    stop = datetime.max.replace(tzinfo=UTC)
    start = stop - timedelta(microseconds=1)
    window = ModifiedWindow(modified_from=start, modified_before=stop)
    assert window._includes(start)
    assert not window._includes(stop)


def test_select__raises_for_incomparable_dates_only_when_compared() -> None:
    aware = datetime(2026, 1, 1, tzinfo=UTC)
    window = ModifiedWindow(modified_from=aware, modified_before=aware.replace(tzinfo=None))
    missing = RemoteFile(path=Path("a"), size=0, modified=None, checksum=None)
    assert window.select([missing, replace(missing, modified=aware - timedelta(days=1))]) == []
    with pytest.raises(TypeError, match="offset-naive and offset-aware"):
        window.select([replace(missing, modified=aware)])
    with pytest.raises(TypeError, match="offset-naive and offset-aware"):
        window._includes(aware)


def test_select__uses_same_listing_for_filtering_and_returned_files(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    start = datetime(2026, 1, 1, tzinfo=UTC)
    window = ModifiedWindow(modified_from=start, modified_before=start + timedelta(days=1))
    original = RemoteFile(path=Path("keep"), size=1, modified=start, checksum=None)
    entries = [original, replace(original, path=Path("outside"), modified=window.modified_before)]
    monkeypatch.setattr(
        "photo_keeper.config.modified_window.logger.info",
        Mock(side_effect=lambda *_: entries.reverse()),
    )

    selected = window.select(entries)
    assert len(selected) == 1
    assert selected[0] is original
