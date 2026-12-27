import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Remote

/-- With no modification window, selection returns every listing row in order and reports a missing
count of zero. -/
@[simp] theorem unrestricted_selection (l : Listing) : l.select none = some (l.rows, 0) := rfl

/-- Selecting a listing with a window gives the same result as applying that window directly to its
row timestamps, including the missing count or a failed comparison. -/
theorem bounded_selection (l : Listing) (w : ModifiedWindow Time.HostTime) :
    l.select (some w) = (w.select Time.compareHostTime Listed.timestamp l.rows.toList).map
      (fun (kept, missing) => (kept.toArray, missing)) := by
  cases h : w.select Time.compareHostTime Listed.timestamp l.rows.toList with
  | none => simp [Listing.select, h]
  | some pair => obtain ⟨_, _⟩ := pair; simp [Listing.select, h]

/-- Adding a list of rows to the upstream index puts the checksums of rows of the requested size
before that size's existing checksums, in listing order and including missing checksums. -/
theorem prepend_rows_at_size (rows : List Listed) (p : Presence) (size : Int) :
    (rows.foldr (fun r acc => acc.prepend r.folded r.size r.checksum) p).bySize.getD size [] =
      (rows.filter (fun r => r.size == size)).map (·.checksum) ++ p.bySize.getD size [] := by
  induction rows with
  | nil => simp
  | cons r rs ih =>
    simp only [Presence.prepend] at ih
    by_cases h : r.size = size <;>
      simp [Presence.prepend, Std.HashMap.getD_insert, h, ih]

end PhotoKeeper.Remote
