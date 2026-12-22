from dataclasses import replace
from pathlib import Path

import pytest

from photo_keeper.bindings.conversions import path_parts
from photo_keeper.bindings.library import library
from photo_keeper.bindings.plan_paths import plan_paths
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.step_config import StepConfig
from photo_keeper.config.step_parser import StepParser
from photo_keeper.layout import Layout


def test_path_parts__uses_python_unicode_casefold_and_preserves_surrogates() -> None:
    assert path_parts(Path("//Straße/\udcff")) == [
        (b"//", b"//"),
        ("Straße".encode(), b"strasse"),
        (b"\xed\xb3\xbf", b"\xed\xb3\xbf"),
    ]


def test_plan_paths__encodes_outputs_and_distinguishes_previous_and_remote(
    copy_step: StepConfig,
) -> None:
    dest = path_parts(copy_step.destination.path)
    remote = path_parts(Path("cloud:/inbox"))
    previous = replace(copy_step, source="previous", delete_source=True)
    local = replace(copy_step, source=Layout(Path("/raw")))
    assert plan_paths([copy_step, previous, local]) == [
        (remote, ([dest], False)),
        (None, ([dest], True)),
        (path_parts(Path("/raw")), ([dest], False)),
    ]


def test__check_paths__reports_first_step_overlapping_an_earlier_route(
    copy_step: StepConfig,
) -> None:
    dated = Layout(Path("/Straße/{year}"))
    first = replace(copy_step, kind="organize", routes=(("video", dated),))
    second = replace(copy_step, source="previous", destination=Layout(Path("/STRASSE/2024")))
    with pytest.raises(ConfigError, match="chain step 2 output overlaps"):
        StepParser._check_paths(steps=[first, second], chain_label="chain")


def test_parse__earlier_overlap_precedes_later_malformed_step() -> None:
    with pytest.raises(ConfigError, match="chain step 1 output overlaps"):
        StepParser.parse(
            value=[{"type": "copy", "from": {"local": "/in"}, "to": "/in/out"}, {}],
            chain_label="chain",
        )


def test_plan_locks__access_types_are_private_to_lean() -> None:
    assert library.lock_entries(library.plan_locks([])) == []
    assert library.registry.find_type("PhotoKeeper.Paths.PathAccess") is None
    assert library.registry.find_type("PhotoKeeper.Paths.AccessMode") is None
    assert not hasattr(library, "layout_overlaps")
    assert not hasattr(Layout, "overlaps")
