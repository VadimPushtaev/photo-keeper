import PhotoKeeper.Remote.Plan
namespace PhotoKeeper.Remote

@[simp] theorem keep_unverified (absent dryRun : Bool) : admission false absent dryRun = .keep := rfl
@[simp] theorem keep_present (verified dryRun : Bool) : admission verified false dryRun = .keep := by
  cases verified <;> rfl

end PhotoKeeper.Remote
