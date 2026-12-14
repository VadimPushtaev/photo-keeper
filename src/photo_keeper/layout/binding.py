"""Python value types for the Lean folder layout."""

from pathlib import Path

from photo_keeper._lean_runtime.library import LeanLibrary

library = LeanLibrary(
    (Path(__file__).resolve().parents[1] / "_lean_runtime") / "libPhotoKeeper.so", "PhotoKeeper"
)
FIELDS = frozenset(library.field_names(None))
