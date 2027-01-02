import PhotoKeeper.Remote.Staging

open PhotoKeeper.Remote.Staging

example : candidate ⟨".photo-keeper-stage-abc".toUTF8, "file", 0⟩ = true := by native_decide
example : candidate ⟨".photo-keeper-run-abc".toUTF8, "file", 0⟩ = false := by native_decide
example : candidate ⟨".photo-keeper-stage-abc".toUTF8, "other", 0⟩ = false := by native_decide

-- A busy lock avoids even a failing metadata read.
example : mayRemove (m := Option) dayNs false none none "ab" none = some false := rfl
example : Id.run (mayRemove dayNs true 0 "ab 42" "ab" (some "42")) = true := by native_decide
example : Id.run (mayRemove dayNs true 1 "ab 42" "ab" (some "42")) = false := by native_decide
example : Id.run (mayRemove dayNs true 0 "ab 42" "ab" (some "43")) = false := by native_decide
