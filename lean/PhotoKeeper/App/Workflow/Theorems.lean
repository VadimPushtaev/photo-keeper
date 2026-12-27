import PhotoKeeper.App.Workflow.Lemmas

namespace PhotoKeeper.App

/-- An unsuccessful cleanup contributes its counters and no later cleanup can affect the result. -/
theorem cleanup_failure_stops (clean : Array α → α → Counts) (earlier : Array α)
    (counts : Counts) (run : α) (rest : List α) (failed : (clean earlier run).failed ≠ 0) :
    cleanupPass (m := Id) clean earlier counts (run :: rest) = counts.add (clean earlier run) := by
  simp [cleanupPass, bind, pure, failed]

end PhotoKeeper.App
