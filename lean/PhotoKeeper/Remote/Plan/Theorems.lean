import PhotoKeeper.Remote.Plan.Lemmas
namespace PhotoKeeper.Remote

/-- Remote cleanup authorizes deletion using a particular archive path exactly when that path is the
verified copy, the upstream check reports absence, and the run is live. -/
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

/-- The copy plan requests a download exactly when there is no verified existing copy and the run is
live, regardless of the date mode. -/
theorem downloads_only_missing_live_files (mode : Dating) (existing : Option path) (dryRun : Bool) :
    planCopy mode existing dryRun = .download ↔ existing = none ∧ dryRun = false := by
  cases existing <;> cases dryRun <;> cases mode <;> simp [planCopy]

/-- Every batch selected from the listing has at most the plan's configured number of rows, for any
batch index. -/
theorem batch_respects_limit (p : Plan) (rows : Array α) (slot : Nat) :
    (p.batch rows slot).size ≤ p.batchSize := by
  simp [Plan.batch, Nat.add_mul]
  omega

end PhotoKeeper.Remote
