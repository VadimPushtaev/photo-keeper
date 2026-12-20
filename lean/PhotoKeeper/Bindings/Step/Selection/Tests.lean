import PhotoKeeper.Bindings.Step.Selection

open PhotoKeeper PhotoKeeper.Bindings

private def window : ModifiedWindow HostTime := ⟨(10, 1, some 0), (12, 1, some 0)⟩
private def listing : List (Option HostTime) := [none, some (10, 0, none), some (12, 1, some 0)]

example : selectIndices none listing = some (none, 0) := rfl
example : selectIndices (some window) listing = some (some [1], 1) := by decide
example : selectIndices (some window) [none] = some (some [], 1) := by decide
