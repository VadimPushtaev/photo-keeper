import PhotoKeeper.Local.Cleanup.Lemmas
namespace PhotoKeeper.Local
/-- Local cleanup chooses removal exactly when the file is absent upstream, the raw and archived
copies both pass verification, and the run is live. -/
theorem unlink_requires_evidence (present raw archive dry : Bool) :
    admit (m := Id) present raw archive dry = .remove ↔
      present = false ∧ raw = true ∧ archive = true ∧ dry = false := by
  cases present <;> cases raw <;> cases archive <;> cases dry <;> simp [admit, pure, bind]
end PhotoKeeper.Local
