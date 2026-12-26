"""Raw Lean layout type and its folder query, before Python error translation."""

from photo_keeper.bindings import conversions
from photo_keeper.bindings.library import library

LayoutValue = library.value_class(
    "make_layout",
    prepare=conversions.layout_args,
    properties=("root", "fields"),
    inputs={
        "year": conversions.decimal,
        "month": conversions.decimal,
        "relative": conversions.encode_path,
    },
    results={
        "root": conversions.path,
        "render": conversions.path,
        "file_destination": conversions.path,
        "fields": frozenset,
    },
)
discover_plan = LayoutValue.discover
