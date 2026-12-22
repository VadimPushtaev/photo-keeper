import PhotoKeeper.Layout.Overlap

namespace PhotoKeeper.Layout.Overlap

theorem compatible_comm (a b : Component) : compatible a b = compatible b a := by
  simp only [compatible, BEq.comm (a := a.2) (b := b.2)]
  rw [Bool.and_comm ((a.2 == "/") || (a.2 == "//"))]
  ac_rfl

@[simp] theorem compatible_self (a : Component) : compatible a a = true := by
  simp [compatible]

theorem overlaps_symmetric (a b : List Component) : overlaps a b = overlaps b a := by
  induction a generalizing b with
  | nil => cases b <;> rfl
  | cons x xs ih =>
    cases b with
    | nil => rfl
    | cons y ys => simp only [overlaps, compatible_comm x y, ih ys]

end PhotoKeeper.Layout.Overlap
