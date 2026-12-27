import PhotoKeeper.Storage.Publish

open PhotoKeeper.Storage

example : vacant true true = .conflict := rfl
example : (splitName "a.b.jpg".toUTF8).2 = ".jpg".toUTF8 := by native_decide
example : (splitName ".hidden".toUTF8).2.isEmpty := by native_decide
example : truncateName "旅行".toUTF8 4 = "旅".toUTF8 := by native_decide
