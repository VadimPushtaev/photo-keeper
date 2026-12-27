import PhotoKeeper.ModifiedWindow.Lemmas

namespace PhotoKeeper.ModifiedWindow

/-- An integer timestamp is inside the window exactly when it is at or after the start and strictly
before the end. -/
theorem includes_half_open (w : ModifiedWindow Int) (t : Int) :
    w.includes (fun a b => some (compare a b)) t =
      some (decide (w.modified_from ≤ t ∧ t < w.modified_before)) := by
  by_cases lo : compare t w.modified_from = .lt
  · have h := Int.compare_eq_lt.mp lo
    simp [includes, lo, Int.not_le.mpr h]
  · have h := Int.compare_ne_lt.mp lo
    by_cases hi : compare t w.modified_before = .lt
    · simp [includes, lo, hi, h, Int.compare_eq_lt.mp hi]
    · simp [includes, lo, hi, Int.not_lt.mpr (Int.compare_ne_lt.mp hi)]

/-- If every pair of timestamps can be compared, filtering any file listing by its modification
window returns a result. -/
theorem comparable_listing_has_result (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (total : ∀ a b, (cmp a b).isSome) (rows : List (RemoteFile τ)) :
    (w.selectFiles cmp rows).isSome := by
  apply collect_defined
  intro t
  cases hlo : cmp t w.modified_from with
  | none => simpa [hlo] using total t w.modified_from
  | some lo =>
    cases hhi : cmp t w.modified_before with
    | none => simpa [hhi] using total t w.modified_before
    | some hi => cases lo <;> simp [includes, hlo, hhi]

/-- If window selection succeeds, it returns exactly the files whose modification times fall inside
the window, preserving their order and any duplicates. The missing count is the number of files
without a modification time. -/
theorem selection_contract (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (rows : List (RemoteFile τ)) (kept : List (RemoteFile τ)) (missing : Nat)
    (ok : w.selectFiles cmp rows = some (kept, missing)) :
    kept = rows.filter (fun r => (r.modified.bind (w.includes cmp)).getD false) ∧
    missing = rows.countP (fun r => r.modified.isNone) := by
  simpa using collect_result w cmp RemoteFile.modified rows [] 0 kept missing ok

end PhotoKeeper.ModifiedWindow
