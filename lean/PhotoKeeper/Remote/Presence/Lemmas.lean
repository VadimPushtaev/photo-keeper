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

theorem resolved_absence_has_check (p : Presence) (name : String) (size : Int)
    (digest : String → String) (fuel : Nat) (known : List Checksum)
    (absent : resolve (m := Id) p name size digest fuel known = false) :
    ∃ evidence, p.check name size evidence = .absent := by
  induction fuel generalizing known with
  | zero => contradiction
  | succ n ih =>
    cases h : p.check name size known with
    | absent => exact ⟨known, h⟩
    | present => simp [resolve, h, pure] at absent
    | hash kind => exact ih _ (by simpa [resolve, h, bind] using absent)

end PhotoKeeper.Remote
