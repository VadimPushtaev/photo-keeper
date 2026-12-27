import PhotoKeeper.Layout.Template

open PhotoKeeper.Layout PhotoKeeper.Layout.Template

example : fields ["{month}", "in-{year}", "{month}"] = ["{month}"].map String.toUTF8 := by cbv
example : root ["/", "photos", "{year}", "raw"] [] none = ["/", "photos"].map String.toUTF8 := by cbv
example : render ["{year}", "{month}", "clip"] 42 3 = ["0042", "03", "clip"].map String.toUTF8 := by cbv
example : render ["{year}", "{month}"] (-1) 123 = ["-001", "123"].map String.toUTF8 := by cbv
example : datePart "{year}" "2_24" = none := by cbv

example : render ["{year}"] (10^50) 1 = [(toString ((10:Int)^50)).toUTF8] := by cbv
example : render ["{year}"] (-(10^50)) 1 = [(toString (-((10:Int)^50))).toUTF8] := by cbv
