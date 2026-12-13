import PhotoKeeper.Layout

open PhotoKeeper.Layout

private def archive : PhotoKeeper.Layout :=
  ⟨[("/", "/"), ("Camera", "camera"), ("{year}", "{year}")], none⟩

example : archive.root = ["/", "Camera"].map String.toUTF8 := by cbv
example : archive.render 7 12 = ["/", "Camera", "0007"].map String.toUTF8 := by cbv
example : joinParts ["//", "旅行", "raw"] = "//旅行/raw".toUTF8 := by cbv

example : relativeParts ["/", "raw"] [] = none := by cbv
