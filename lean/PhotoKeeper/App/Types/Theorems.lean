import PhotoKeeper.App.Types.Lemmas

namespace PhotoKeeper.App.Counts

/-- Combining the results of groups of steps preserves every summary field. -/
theorem regroup (a b c : Counts) : (a.add b).add c = a.add (b.add c) := by
  simp [add, Nat.add_assoc]

/-- Later successes cannot clear a previously reported failure. -/
theorem failures_persist (a b : Counts) : a.failed ≤ (a.add b).failed := by simp

end PhotoKeeper.App.Counts
