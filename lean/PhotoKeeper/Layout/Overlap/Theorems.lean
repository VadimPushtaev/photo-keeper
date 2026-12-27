import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Layout.Overlap

/-- A layout path overlaps every path formed by appending components to it, including the path
itself. -/
theorem ancestor_overlaps_descendant (path suffix : List Component) :
    overlaps path (path ++ suffix) = true := by
  induction path with
  | nil => rfl
  | cons x xs ih => simp [overlaps, ih]

end PhotoKeeper.Layout.Overlap
