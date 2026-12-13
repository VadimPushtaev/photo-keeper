import PhotoKeeper.Layout.Overlap

namespace PhotoKeeper.Layout.Overlap

theorem compatible_comm (a b : Component) : compatible a b = compatible b a := by
  simp only [compatible, BEq.comm (a := a.2) (b := b.2)]
  rw [Bool.and_comm ((a.2 == "/") || (a.2 == "//"))]
  ac_rfl

@[simp] theorem compatible_self (a : Component) : compatible a a = true := by
  simp [compatible]

end PhotoKeeper.Layout.Overlap
