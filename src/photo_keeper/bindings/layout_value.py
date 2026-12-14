"""Raw Lean layout type and its folder query, before Python error translation."""

from photo_keeper.bindings import conversions
from photo_keeper.bindings.library import library

LayoutValue = library.value_class(
    "make_layout",
    prepare=conversions.layout_args,
    properties=("root", "fields"),
    inputs={"year": conversions.decimal, "month": conversions.decimal},
    results={
        "root": conversions.path,
        "render": conversions.path,
        "fields": frozenset,
        "overlaps": bool,
    },
)
folder_rows = LayoutValue.folders
