import json
from datetime import UTC, datetime
from pathlib import Path

from photo_keeper.bindings.library import library
from photo_keeper.bindings.listings import (
    encoded_chunks,
    folded_name,
    listing_row,
    listing_stamp,
    snapshot,
)
from photo_keeper.bindings.rclone_rows import candidate
from tests.listing_helpers import contains


def test_folded_name__uses_unicode_casefold_and_preserves_surrogates() -> None:
    assert (
        folded_name(Path("Straße/\udcff"))
        == "strasse/\udcff".encode("utf-8", "surrogatepass").hex()
    )


def test_listing_stamp__keeps_calendar_date_offset_and_fraction() -> None:
    stamp = datetime(2026, 12, 31, 23, 59, 59, 123456, tzinfo=UTC)
    row = listing_stamp(stamp)
    assert row is not None
    assert (row["year"], row["month"], row["iso"]) == (2026, 12, stamp.isoformat())
    assert listing_stamp(None) is None


def test_listing_row__encodes_local_snapshot() -> None:
    assert listing_row(path=Path("IMG"), size=3, modified=None, checksum=("sha256", "abc")) == {
        "path": [73, 77, 71],
        "folded": b"img".hex(),
        "size": 3,
        "modified": None,
        "checksum": ["sha256", "abc"],
    }


def test_encoded_chunks__splits_input_and_preserves_every_row_in_order() -> None:
    chunks = encoded_chunks({"size": size} for size in range(1000))
    assert len(chunks) > 1
    assert [row["size"] for chunk in chunks for row in json.loads(chunk)] == list(range(1000))
    assert encoded_chunks([]) == []


def test_snapshot__does_not_retain_mutable_input() -> None:
    row = listing_row(path=Path("IMG"), size=3, modified=None, checksum=("sha256", "abc"))
    result = snapshot([row])
    row.clear()
    index = library.upstream_index([result])
    assert contains(index, b"img".hex(), "1")
    assert contains(index, "", "3", ("sha256", "abc"))


def test_candidate__keeps_literal_name_for_native_validation() -> None:
    raw = candidate({"Path": "a/../b", "Size": True, "ModTime": "invalid", "Hashes": ["bad"]})
    assert raw is not None
    assert raw["path"] == list(b"a/../b")
    assert raw["size"] is None
    assert raw["hashes"] is None
    assert raw["timeValid"] is False
    assert candidate(None) is None
