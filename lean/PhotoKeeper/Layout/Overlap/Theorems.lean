import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Layout.Overlap

theorem ancestor_overlaps_descendant (path suffix : List Component) :
    overlaps path (path ++ suffix) = true := by
  induction path with
  | nil => rfl
  | cons x xs ih => simp [overlaps, ih]

end PhotoKeeper.Layout.Overlap
