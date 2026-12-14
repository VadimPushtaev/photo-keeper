from photo_keeper.bindings.conversions import folder_path
from photo_keeper.bindings.library import library

Folder = library.record_class("PhotoKeeper.Layout.Folder", decode={"path": folder_path})
