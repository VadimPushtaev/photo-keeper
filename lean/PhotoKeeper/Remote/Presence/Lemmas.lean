import PhotoKeeper.Remote.Presence

namespace PhotoKeeper.Remote

@[simp] theorem check_known_name (p : Presence) (name : String) (size : Int) (known)
    (h : p.names.contains name = true) : p.check name size known = .present := by
  simp [Presence.check, h]

theorem compareSums_absent (known : List Checksum) (rows : List (Option Checksum))
    (h : compareSums known rows = .absent) :
    ∀ row ∈ rows, ∃ kind expected actual, row = some (kind, expected) ∧
      known.lookup kind = some actual ∧ actual ≠ expected := by
  induction rows with
  | nil => simp
  | cons row rest ih =>
    cases row with
    | none => simp [compareSums] at h
    | some pair =>
      obtain ⟨kind, expected⟩ := pair
      simp only [compareSums] at h
      split at h
      · contradiction
      · rename_i actual found
        split at h
        · contradiction
        · rename_i different
          intro r hr
          rcases List.mem_cons.mp hr with rfl | hr
          · exact ⟨_, _, _, rfl, found, by simpa using different⟩
          · exact ih h r hr

end PhotoKeeper.Remote
