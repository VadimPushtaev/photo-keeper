import PhotoKeeper.Layout.Directory

open PhotoKeeper.Layout

example : escapingPart ".." = true := by decide
example : escapingPart ".photos" = false := by decide
example : escapingPart "." = true := by decide
