import PhotoKeeper.Remote.Plan
open PhotoKeeper.Remote

example : admission true true true = .preview := rfl
private def plan : Plan := ⟨⟨[], none⟩, .fixed, none, 2⟩
example : plan.batchCount 5 = 3 := rfl
example : plan.batch #[1, 2, 3, 4, 5] 2 = #[5] := rfl
