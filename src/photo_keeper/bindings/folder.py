from photo_keeper.bindings.library import library
from photo_keeper.bindings.conversions import folder_path

Folder = library.record_class("PhotoKeeper.Layout.Folder", decode={"path": folder_path})
