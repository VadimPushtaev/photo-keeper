import PhotoKeeper.Local.Cleanup.Lemmas
namespace PhotoKeeper.Local
theorem unlink_requires_evidence (present raw archive dry : Bool) :
    admit (m := Id) present raw archive dry = .remove ↔
      present = false ∧ raw = true ∧ archive = true ∧ dry = false := by
  cases present <;> cases raw <;> cases archive <;> cases dry <;> simp [admit, pure, bind]
end PhotoKeeper.Local
