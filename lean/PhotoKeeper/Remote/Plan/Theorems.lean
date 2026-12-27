import PhotoKeeper.Remote.Plan.Lemmas
namespace PhotoKeeper.Remote

theorem deletion_requires_verified_absence_and_live_run (verified absent dryRun : Bool) :
    admission verified absent dryRun = .delete ↔ verified = true ∧ absent = true ∧ dryRun = false := by
  cases verified <;> cases absent <;> cases dryRun <;> decide

end PhotoKeeper.Remote
