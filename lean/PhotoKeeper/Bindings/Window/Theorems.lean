import PhotoKeeper.Bindings.Window
import PhotoKeeper.ModifiedWindow.Lemmas

namespace PhotoKeeper.Bindings

/-- The Python-facing batch call returns precisely the input positions accepted by
the same time comparison used for a single file, in their original order. -/
theorem selected_indices (w : WindowBounds) (stamps : List (Option HostTime))
    (indices : List Nat) (missing : Nat) (ok : select_rows w stamps = some (indices, missing)) :
    indices = ((stamps.zipIdx.filter fun row =>
      (row.1.bind (includes w)).getD false).map Prod.snd) ∧
    missing = stamps.zipIdx.countP (fun row => row.1.isNone) := by
  cases hs : ModifiedWindow.select w compareHostTime
      (fun row => row.1.map listingTime) stamps.zipIdx with
  | none => simp [select_rows, hs] at ok
  | some result =>
    obtain ⟨rows, n⟩ := result
    obtain ⟨rfl, rfl⟩ : rows.map Prod.snd = indices ∧ n = missing := by
      simpa [select_rows, hs] using ok
    obtain ⟨kept, count⟩ :=
      ModifiedWindow.collect_result w compareHostTime
        (fun (row : Option HostTime × Nat) => row.1.map listingTime) stamps.zipIdx [] 0 rows n hs
    simp only [List.reverse_nil, List.nil_append, Nat.zero_add] at kept count
    constructor
    · rw [kept]
      congr 1
      apply List.filter_congr
      intro row _
      cases row.1 <;> simp [includes]
    · simpa using count

end PhotoKeeper.Bindings
