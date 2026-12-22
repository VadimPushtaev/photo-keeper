import PhotoKeeper.Paths.Access.Lemmas

namespace PhotoKeeper.Paths

theorem run_conflict_symmetric (xs ys : List PathAccess) :
    (firstConflict xs ys).isSome = (firstConflict ys xs).isSome := by
  apply Bool.eq_iff_iff.mpr
  rw [firstConflict_exists, firstConflict_exists]
  constructor <;> rintro ⟨a, ha, b, hb, h⟩ <;> exact ⟨b, hb, a, ha, (conflicts_comm a b) ▸ h⟩

theorem publishers_can_share (a b : Layout) :
    (PathAccess.mk a .publish).conflicts ⟨b, .publish⟩ = false := rfl

theorem delete_conflicts_on_overlap (a b : Layout) (mode : AccessMode) :
    (PathAccess.mk a .delete).conflicts ⟨b, mode⟩ = pathsOverlap a b := by
  cases mode <;> rfl

theorem publish_to_delete_preserves_conflict (a b : Layout) (mode : AccessMode)
    (h : (PathAccess.mk a .publish).conflicts ⟨b, mode⟩ = true) :
    (PathAccess.mk a .delete).conflicts ⟨b, mode⟩ = true := by
  rw [delete_conflicts_on_overlap]
  exact (Bool.and_eq_true_iff.mp h).2

end PhotoKeeper.Paths
