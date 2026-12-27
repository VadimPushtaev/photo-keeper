import PhotoKeeper.Remote.Listing.Lemmas
import PhotoKeeper.ModifiedWindow.Lemmas

namespace PhotoKeeper.Remote

/-- If filtering a listing by a window succeeds, the result contains exactly the rows whose
timestamps fall inside the window, in their original order with duplicates preserved. The missing
count equals the number of rows without a timestamp. -/
theorem selected_listing (l : Listing) (w : ModifiedWindow Time.HostTime)
    (kept : Array Listed) (missing : Nat) (ok : l.select (some w) = some (kept, missing)) :
    kept.toList = l.rows.toList.filter (fun r =>
      (r.timestamp.bind (w.includes Time.compareHostTime)).getD false) ∧
    missing = l.rows.toList.countP (fun r => r.timestamp.isNone) := by
  rw [bounded_selection] at ok
  cases h : w.select Time.compareHostTime Listed.timestamp l.rows.toList with
  | none => simp [h] at ok
  | some pair =>
    obtain ⟨rows, n⟩ := pair
    obtain ⟨rfl, rfl⟩ : rows.toArray = kept ∧ n = missing := by simpa [h] using ok
    simpa using ModifiedWindow.collect_result w Time.compareHostTime
      Listed.timestamp l.rows.toList [] 0 rows n h

/-- For any given size, the upstream index contains one checksum entry for every row of that size,
in listing order across all snapshots, including rows with an unknown checksum. -/
theorem presence_preserves_upstream_rows (listings : List Listing) (size : Int) :
    (Listing.presence listings).bySize.getD size [] =
      listings.flatMap fun l => (l.rows.toList.filter (fun r => r.size == size)).map (·.checksum) := by
  induction listings with
  | nil => simp [Listing.presence]
  | cons l ls ih =>
    change (l.rows.foldr _ (Listing.presence ls)).bySize.getD size [] = _
    rw [← Array.foldr_toList, prepend_rows_at_size, ih]
    rfl

end PhotoKeeper.Remote
