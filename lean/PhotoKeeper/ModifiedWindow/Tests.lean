import PhotoKeeper.ModifiedWindow

open PhotoKeeper

private def window : ModifiedWindow Int := ⟨-2, 2⟩
private def cmp (a b : Int) := some (compare a b)

example : window.includes cmp (-2) = some true := by decide
example : window.includes cmp 2 = some false := by decide
example : window.select cmp id [some 1, none, some 2, some (-2), some 1] =
    some ([some 1, some (-2), some 1], 1) := by decide
example : window.includes (fun _ _ => none) 0 = none := rfl
