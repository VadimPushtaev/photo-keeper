import PhotoKeeper.Layout.Template.Lemmas

namespace PhotoKeeper.Layout.Template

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

theorem explicit_base_wins (parts parent base : List Name) :
    root parts parent (some base) = base := rfl

theorem accepted_date_passes_scan_filter (field name : Name) (n : Nat)
    (accepted : datePart field name = some n) :
    name.size = dateWidth field ∧ name.data.all (fun c => 48 ≤ c && c ≤ 57) := by
  unfold datePart at accepted
  split at accepted
  · contradiction
  · rename_i guard
    simpa using guard

theorem accepted_month_is_calendar_month (name : Name) (n : Nat)
    (accepted : datePart "{month}" name = some n) :
    name.size = 2 ∧ 1 ≤ n ∧ n ≤ 12 := by
  have distinct : "{month}".toByteArray ≠ "{year}".toByteArray := by decide
  simp [datePart, dateWidth, distinct, Option.bind_eq_some_iff] at accepted
  grind

end PhotoKeeper.Layout.Template
