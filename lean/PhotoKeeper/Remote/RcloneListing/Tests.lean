import PhotoKeeper.Remote.RcloneListing
open PhotoKeeper.Remote.RcloneListing

example : safeName "albums/a.jpg".toUTF8 = true := by decide
example : safeName "albums/../a.jpg".toUTF8 = false := by decide
example : safeName "a//b".toUTF8 = false := by decide
example : safeName "/absolute".toUTF8 = false := by decide
example : validDigest 3 "0fF" = true := by decide
example : validDigest 3 "xyz" = false := by decide
