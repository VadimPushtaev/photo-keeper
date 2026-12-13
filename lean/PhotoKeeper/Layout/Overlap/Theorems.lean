import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Layout.Overlap

theorem overlaps_symmetric (a b : List Component) : overlaps a b = overlaps b a := by
  induction a generalizing b with
  | nil => cases b <;> rfl
  | cons x xs ih =>
    cases b with
    | nil => rfl
    | cons y ys => simp only [overlaps, compatible_comm x y, ih ys]

theorem ancestor_overlaps_descendant (path suffix : List Component) :
    overlaps path (path ++ suffix) = true := by
  induction path with
  | nil => rfl
  | cons x xs ih => simp [overlaps, ih]

end PhotoKeeper.Layout.Overlap
