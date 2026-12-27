import PhotoKeeper.Layout.Template.Lemmas

namespace PhotoKeeper.Layout.Template

/-- If a path contains neither date placeholder, rendering it for any year and month returns the
original components in order. -/
theorem render_without_placeholders (parts : List Name) (y m : Int)
    (literal : ∀ p ∈ parts, p ≠ "{year}" ∧ p ≠ "{month}") :
    render parts y m = parts := by
  induction parts with
  | nil => rfl
  | cons p ps ih =>
    obtain ⟨hy, hm⟩ := literal p (by simp)
    change render ([p] ++ ps) y m = p :: ps
    rw [render_append, literal_render p y m hy hm, ih (fun q h => literal q (by simp [h]))]
    rfl

/-- An explicit base is always the template's root, regardless of the template components or parent
path. -/
theorem explicit_base_wins (parts parent base : List Name) :
    root parts parent (some base) = base := rfl

/-- Every directory name accepted for a date field has exactly the required byte length for that
field, and every byte is an ASCII digit. -/
theorem accepted_date_passes_scan_filter (field name : Name) (n : Nat)
    (accepted : datePart field name = some n) :
    name.size = dateWidth field ∧ name.data.all (fun c => 48 ≤ c && c ≤ 57) := by
  unfold datePart at accepted
  split at accepted
  · contradiction
  · rename_i guard
    simpa using guard

/-- Every directory name accepted as a month is two bytes long and represents a month from 1 through
12 inclusive. -/
theorem accepted_month_is_calendar_month (name : Name) (n : Nat)
    (accepted : datePart "{month}" name = some n) :
    name.size = 2 ∧ 1 ≤ n ∧ n ≤ 12 := by
  have distinct : "{month}".toByteArray ≠ "{year}".toByteArray := by decide
  simp [datePart, dateWidth, distinct, Option.bind_eq_some_iff] at accepted
  grind

end PhotoKeeper.Layout.Template
