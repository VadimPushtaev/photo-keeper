import PhotoKeeper.Bindings.Step.Selection.Lemmas
import PhotoKeeper.ModifiedWindow.Lemmas

namespace PhotoKeeper.Bindings

theorem same_zone_compares_wall_time (a b : HostTime) (same : a.2.1 = b.2.1) :
    compareHostTime a b = some (compare a.1 b.1) := by
  simp [compareHostTime, same]

theorem distinct_aware_zones_compare_instants (a b offsetA offsetB : Int) (zoneA zoneB : Nat)
    (different : zoneA ≠ zoneB) :
    compareHostTime (a, zoneA, some offsetA) (b, zoneB, some offsetB) =
      some (compare (a - offsetA) (b - offsetB)) := by
  simp [compareHostTime, different]

/-- Returning the input listing unchanged is possible exactly for an unrestricted step. -/
theorem unrestricted_indices_iff (window : Option (ModifiedWindow HostTime))
    (stamps : List (Option HostTime)) (missing : Nat) :
    selectIndices window stamps = some (none, missing) ↔ window = none ∧ missing = 0 := by
  cases window with
  | none => simp [selectIndices, StepConfig.selectRemoteFiles, eq_comm]
  | some w =>
    rw [selectIndices_with_window]
    cases w.select compareHostTime (fun row => row.1.map listingTime) stamps.zipIdx <;> simp

theorem valid_window_iff (a b : HostTime) :
    windowError (some ⟨a, b⟩) = none ↔
      a.2.2.isSome ∧ b.2.2.isSome ∧ compareHostTime a b = some .lt := by
  cases ha : a.2.2 <;> cases hb : b.2.2 <;> simp [windowError, ha, hb]

/-- The Python-facing batch call returns precisely the input positions accepted by
the same time comparison used for a single file, in their original order. -/
theorem selected_indices (w : ModifiedWindow HostTime) (stamps : List (Option HostTime))
    (indices : List Nat) (missing : Nat) (ok : selectIndices (some w) stamps = some (some indices, missing)) :
    indices = ((stamps.zipIdx.filter fun row =>
      (row.1.bind (fun t => w.includes compareHostTime (listingTime t))).getD false).map Prod.snd) ∧
    missing = stamps.zipIdx.countP (fun row => row.1.isNone) := by
  cases hs : ModifiedWindow.select w compareHostTime
      (fun row => row.1.map listingTime) stamps.zipIdx with
  | none => simp [selectIndices_with_window, hs] at ok
  | some result =>
    obtain ⟨rows, n⟩ := result
    obtain ⟨rfl, rfl⟩ : rows.map Prod.snd = indices ∧ n = missing := by
      simpa [selectIndices_with_window, hs] using ok
    obtain ⟨kept, count⟩ :=
      ModifiedWindow.collect_result w compareHostTime
        (fun (row : Option HostTime × Nat) => row.1.map listingTime) stamps.zipIdx [] 0 rows n hs
    simp only [List.reverse_nil, List.nil_append, Nat.zero_add] at kept count
    constructor
    · rw [kept]
      congr 1
      apply List.filter_congr
      intro row _
      cases row.1 <;> simp
    · simpa using count

end PhotoKeeper.Bindings
