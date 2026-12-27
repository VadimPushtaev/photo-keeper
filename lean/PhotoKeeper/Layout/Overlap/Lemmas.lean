import PhotoKeeper.Layout.Overlap

namespace PhotoKeeper.Layout.Overlap

/-- Swapping two path components gives the same answer when checking whether they are compatible. -/
theorem compatible_comm (a b : Component) : compatible a b = compatible b a := by
  simp only [compatible, BEq.comm (a := a.2) (b := b.2)]
  rw [Bool.and_comm ((a.2 == "/") || (a.2 == "//"))]
  ac_rfl

/-- Every path component is compatible with itself. -/
@[simp] theorem compatible_self (a : Component) : compatible a a = true := by
  simp [compatible]

/-- Swapping two component lists gives the same answer when checking whether their paths overlap. -/
theorem overlaps_symmetric (a b : List Component) : overlaps a b = overlaps b a := by
  induction a generalizing b with
  | nil => cases b <;> rfl
  | cons x xs ih =>
    cases b with
    | nil => rfl
    | cons y ys => simp only [overlaps, compatible_comm x y, ih ys]

end PhotoKeeper.Layout.Overlap
