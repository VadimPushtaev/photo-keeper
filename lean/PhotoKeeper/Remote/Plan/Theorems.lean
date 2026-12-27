import PhotoKeeper.Remote.Plan.Lemmas
namespace PhotoKeeper.Remote

theorem deletion_requires_verified_absence_and_live_run (verified : Option path)
    (present : path → Bool) (dryRun : Bool) (file : path) :
    admission (m := Id) verified present dryRun = .delete file ↔
      verified = some file ∧ present file = false ∧ dryRun = false := by
  cases verified with
  | none => simp [admission]
  | some p =>
    cases h : present p <;> cases dryRun <;> simp [admission, h, bind, pure]
    · constructor
      · intro same
        cases same
        exact ⟨rfl, h⟩
      · rintro ⟨rfl, _⟩
        rfl
    · rintro rfl
      exact h

end PhotoKeeper.Remote
