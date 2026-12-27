import PhotoKeeper.Config.Values

open PhotoKeeper.Config

example : safeRelative "Камера/__raw__" = true := by native_decide
example : safeRelative "trip//raw" = false := by native_decide
example : safeRelative "trip/../out" = false := by native_decide
example : remoteRoot "remote:/" = true := by native_decide

example : validRate ⟨5, 324⟩ = true := by native_decide
example : validRate ⟨maxRateInteger+1, 0⟩ = false := by native_decide
