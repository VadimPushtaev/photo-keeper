import PhotoKeeper.Remote.Transport

open PhotoKeeper.Remote.Transport

example : manifest #["# file[1].jpg".toUTF8, "nested/фото".toUTF8] =
    "# file[1].jpg\nnested/фото\n".toUTF8 := by native_decide
example : canDelete "photos:/.PHOTO-KEEPER-CLEANUP/day" = false := by native_decide
example : canDelete "photos:album" = true := by native_decide
