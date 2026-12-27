import PhotoKeeper.Media.Tags
open PhotoKeeper.Media Lean
example : (metadataRecord 1 "[{}]").isSome := by native_decide
example : metadataRecord 0 "[]" = none := by native_decide
example : candidateDates (Json.mkObj [("CreateDate","later"), ("DateTimeOriginal","first")])
    = ["first", "later"] := by native_decide
example : hasCamera (Json.mkObj [("Make","   "),("Model"," Nikon ")]) := by native_decide
example : !hasCamera (Json.mkObj [("Make", String.singleton (Char.ofNat 0xa0))]) := by native_decide
