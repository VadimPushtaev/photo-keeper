import PhotoKeeper.Layout.Lemmas
import PhotoKeeper.Layout.Overlap.Lemmas

namespace PhotoKeeper.Layout

theorem layout_overlaps_itself (layout : PhotoKeeper.Layout) : layout.overlaps layout = true := by
  unfold overlaps
  induction layout.components with
  | nil => rfl
  | cons x xs ih => simp [Overlap.overlaps, ih]

theorem changing_base_only_changes_root (parts : List Overlap.Component) (a b : List Name) (y m : Int) :
    let first := PhotoKeeper.Layout.mk parts (some a)
    let second := PhotoKeeper.Layout.mk parts (some b)
    first.root = a ∧ second.root = b ∧ first.fields = second.fields ∧ first.render y m = second.render y m := by
  simp [root_with_base, fields, render, PhotoKeeper.Layout.parts]

end PhotoKeeper.Layout
