import PhotoKeeper.Storage.Publish

open PhotoKeeper.Storage

example : vacant true true = .conflict := rfl
example : truncateName "旅行".toUTF8 4 = "旅".toUTF8 := by native_decide
