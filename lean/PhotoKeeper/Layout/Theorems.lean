import PhotoKeeper.Layout.Lemmas
import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Layout

/-- Every layout overlaps itself. -/
theorem layout_overlaps_itself (layout : PhotoKeeper.Layout) : layout.overlaps layout = true := by
  unfold overlaps
  induction layout.components with
  | nil => rfl
  | cons x xs ih => simp [Overlap.overlaps, ih]

/-- For the same layout components, each explicit base becomes the root. Both layouts have the same
date fields and render the same path for any given year and month. -/
theorem changing_base_only_changes_root (parts : List Overlap.Component) (a b : List Name) (y m : Int) :
    let first := PhotoKeeper.Layout.mk parts (some a)
    let second := PhotoKeeper.Layout.mk parts (some b)
    first.root = a ∧ second.root = b ∧ first.fields = second.fields ∧ first.render y m = second.render y m := by
  simp [root_with_base, fields, render, PhotoKeeper.Layout.parts]

end PhotoKeeper.Layout
