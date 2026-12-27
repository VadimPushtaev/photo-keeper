import PhotoKeeper.Remote.Listing.Lemmas
import PhotoKeeper.ModifiedWindow.Lemmas

namespace PhotoKeeper.Remote

/-- Selection keeps complete records in their original order, including duplicates.
The missing count covers only entries whose modification time is unavailable. -/
theorem selected_listing (l : Listing) (w : ModifiedWindow Bindings.HostTime)
    (kept : Array Listed) (missing : Nat) (ok : l.select (some w) = some (kept, missing)) :
    kept.toList = l.rows.toList.filter (fun r =>
      (r.timestamp.bind (w.includes Bindings.compareHostTime)).getD false) ∧
    missing = l.rows.toList.countP (fun r => r.timestamp.isNone) := by
  rw [bounded_selection] at ok
  cases h : w.select Bindings.compareHostTime Listed.timestamp l.rows.toList with
  | none => simp [h] at ok
  | some pair =>
    obtain ⟨rows, n⟩ := pair
    obtain ⟨rfl, rfl⟩ : rows.toArray = kept ∧ n = missing := by simpa [h] using ok
    simpa using ModifiedWindow.collect_result w Bindings.compareHostTime
      Listed.timestamp l.rows.toList [] 0 rows n h

end PhotoKeeper.Remote
