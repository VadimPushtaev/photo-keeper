import PhotoKeeper.Paths.Access.Lemmas

namespace PhotoKeeper.Paths

/-- If a conflict is found between two runs in one order, a conflict is also found in the opposite
order, and conversely. -/
theorem run_conflict_symmetric (xs ys : List PathAccess) :
    (firstConflict xs ys).isSome = (firstConflict ys xs).isSome := by
  apply Bool.eq_iff_iff.mpr
  rw [firstConflict_exists, firstConflict_exists]
  constructor <;> rintro ⟨a, ha, b, hb, h⟩ <;> exact ⟨b, hb, a, ha, (conflicts_comm a b) ▸ h⟩

/-- Two requests for publish access are compatible for any pair of layouts, even when their paths
overlap. -/
theorem publishers_can_share (a b : Layout) :
    (PathAccess.mk a .publish).conflicts ⟨b, .publish⟩ = false := rfl

/-- A request for delete access conflicts with an access in any mode exactly when their paths
overlap. -/
theorem delete_conflicts_on_overlap (a b : Layout) (mode : AccessMode) :
    (PathAccess.mk a .delete).conflicts ⟨b, mode⟩ = pathsOverlap a b := by
  cases mode <;> rfl

/-- If a publish request conflicts with another access, switching that request to delete access on
the same layout preserves the conflict. -/
theorem publish_to_delete_preserves_conflict (a b : Layout) (mode : AccessMode)
    (h : (PathAccess.mk a .publish).conflicts ⟨b, mode⟩ = true) :
    (PathAccess.mk a .delete).conflicts ⟨b, mode⟩ = true := by
  rw [delete_conflicts_on_overlap]
  exact (Bool.and_eq_true_iff.mp h).2

end PhotoKeeper.Paths
