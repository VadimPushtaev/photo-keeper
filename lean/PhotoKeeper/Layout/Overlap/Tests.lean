import PhotoKeeper.Layout.Overlap

open PhotoKeeper.Layout PhotoKeeper.Layout.Overlap

example : compatible ("{year}", "{year}") ("0024", "0024") = true := by cbv
example : compatible ("{year}", "{year}") ("{month}", "{month}") = false := by cbv
example : compatible ("{month}", "{month}") ("13", "13") = false := by cbv
example : compatible ("Straße", "strasse") ("STRASSE", "strasse") = true := by cbv
