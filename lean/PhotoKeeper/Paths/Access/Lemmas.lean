import PhotoKeeper.Paths.Access
import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Paths

theorem mode_conflicts_comm (a b : AccessMode) : a.conflicts b = b.conflicts a := by
  cases a <;> cases b <;> rfl

theorem pathsOverlap_comm (a b : Layout) : pathsOverlap a b = pathsOverlap b a := by
  unfold pathsOverlap
  cases isAbsolute a <;> cases isAbsolute b <;> simp only
  · apply Bool.or_comm
  · apply Layout.Overlap.overlaps_symmetric

theorem conflicts_comm (a b : PathAccess) : a.conflicts b = b.conflicts a := by
  simp only [PathAccess.conflicts, mode_conflicts_comm a.mode, pathsOverlap_comm a.layout]

theorem firstConflict_exists (xs ys : List PathAccess) :
    (firstConflict xs ys).isSome = true ↔ ∃ a ∈ xs, ∃ b ∈ ys, a.conflicts b = true := by
  simp [firstConflict, List.find?_isSome, List.any_eq_true]

end PhotoKeeper.Paths
