import PhotoKeeper.Local.EntryPolicy
open PhotoKeeper.Local

example : classify true ["video".toUTF8] "directory" "video".toUTF8 = .skip := by native_decide
example : classify false [] "file" ".photo-keeper.lock".toUTF8 = .skip := by native_decide
example : classify true [] "other" "symlink".toUTF8 = .skip := rfl
example : classify false [] "file" "photo".toUTF8 = .visit := by native_decide
