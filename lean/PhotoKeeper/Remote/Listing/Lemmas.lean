import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Remote

@[simp] theorem unrestricted_selection (l : Listing) : l.select none = some (l.rows, 0) := rfl

theorem bounded_selection (l : Listing) (w : ModifiedWindow Bindings.HostTime) :
    l.select (some w) = (w.select Bindings.compareHostTime Listed.timestamp l.rows.toList).map
      (fun (kept, missing) => (kept.toArray, missing)) := by
  cases h : w.select Bindings.compareHostTime Listed.timestamp l.rows.toList with
  | none => simp [Listing.select, h]
  | some pair => obtain ⟨_, _⟩ := pair; simp [Listing.select, h]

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
