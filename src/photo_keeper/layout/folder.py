"""Python value types for the Lean folder layout."""

from photo_keeper.layout.binding import library
from photo_keeper.layout.conversions import folder_path

Folder = library.record_class("PhotoKeeper.Layout.Folder", decode={"path": folder_path})
