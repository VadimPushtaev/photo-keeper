import PhotoKeeper.Layout.Folders.Lemmas

open PhotoKeeper.Layout

example : capture { year := some 2025 } "{month}" "06" =
    some { year := some 2025, month := some 6 } := by cbv
example : capture {} "{month}" "00" = none := by cbv
example : capture {} "{month}" "１３" = none := by cbv
example : capture {} "{month}" "6" = none := by cbv

example : entryDates "/photos" "{year}" {} ("other", some 13) = .ok none := by cbv
example : entryDates "/photos" "{month}" {} ("06", none) = .ok (some { month := some 6 }) := by cbv
