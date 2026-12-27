import PhotoKeeper.App.Types.Lemmas

namespace PhotoKeeper.App.Counts

/-- Combining three step summaries gives the same counts whether the first two or the last two are
added first. -/
theorem regroup (a b c : Counts) : (a.add b).add c = a.add (b.add c) := by
  simp [add, Nat.add_assoc]

/-- Combining a summary with a later one leaves the total failure count at least as large as the
first summary's count. -/
theorem failures_persist (a b : Counts) : a.failed ≤ (a.add b).failed := by simp

end PhotoKeeper.App.Counts
