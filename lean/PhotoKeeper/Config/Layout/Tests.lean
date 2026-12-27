import PhotoKeeper.Config.Layout

open PhotoKeeper.Config

example : validParts ["{year}".toUTF8, "phone".toUTF8, "{month}".toUTF8] := by native_decide
example : validParts ["{year}".toUTF8, "{year}".toUTF8] = false := by native_decide
example : validParts ["{week}".toUTF8] = false := by native_decide
