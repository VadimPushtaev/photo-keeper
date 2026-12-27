import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Remote

@[simp] theorem unrestricted_selection (l : Listing) : l.select none = some (l.rows, 0) := rfl

theorem bounded_selection (l : Listing) (w : ModifiedWindow Bindings.HostTime) :
    l.select (some w) = (w.select Bindings.compareHostTime Listed.timestamp l.rows.toList).map
      (fun (kept, missing) => (kept.toArray, missing)) := by
  cases h : w.select Bindings.compareHostTime Listed.timestamp l.rows.toList with
  | none => simp [Listing.select, h]
  | some pair => obtain ⟨_, _⟩ := pair; simp [Listing.select, h]

end PhotoKeeper.Remote
