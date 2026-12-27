import PhotoKeeper.Paths.Access
import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Paths

/-- Swapping two access modes preserves whether those modes conflict. -/
theorem mode_conflicts_comm (a b : AccessMode) : a.conflicts b = b.conflicts a := by
  cases a <;> cases b <;> rfl

/-- Checking two layouts for path overlap gives the same answer in either order. -/
theorem pathsOverlap_comm (a b : Layout) : pathsOverlap a b = pathsOverlap b a := by
  unfold pathsOverlap
  cases isAbsolute a <;> cases isAbsolute b <;> simp only
  · apply Bool.or_comm
  · apply Layout.Overlap.overlaps_symmetric

/-- For two requests to access a path, swapping the requests preserves whether they conflict. -/
theorem conflicts_comm (a b : PathAccess) : a.conflicts b = b.conflicts a := by
  simp only [PathAccess.conflicts, mode_conflicts_comm a.mode, pathsOverlap_comm a.layout]

/-- The conflict search finds a result exactly when at least one requested access from the first
list conflicts with an access from the second. -/
theorem firstConflict_exists (xs ys : List PathAccess) :
    (firstConflict xs ys).isSome = true ↔ ∃ a ∈ xs, ∃ b ∈ ys, a.conflicts b = true := by
  simp [firstConflict, List.find?_isSome, List.any_eq_true]

end PhotoKeeper.Paths
