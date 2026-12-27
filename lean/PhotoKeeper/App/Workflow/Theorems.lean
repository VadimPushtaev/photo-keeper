import PhotoKeeper.App.Workflow.Lemmas

namespace PhotoKeeper.App

/-- An unsuccessful cleanup contributes its counters and no later cleanup can affect the result. -/
theorem cleanup_failure_stops (clean : Array α → α → Counts) (earlier : Array α)
    (counts : Counts) (run : α) (rest : List α) (failed : (clean earlier run).failed ≠ 0) :
    cleanupPass (m := Id) clean earlier counts (run :: rest) = counts.add (clean earlier run) := by
  simp [cleanupPass, bind, pure, failed]

end PhotoKeeper.App

namespace PhotoKeeper.App

/-- Setting a step's source to `previous` makes its resolved inputs exactly the layouts passed in
from the prior step. -/
theorem previous_uses_all_outputs (s : Step) (prior : List Layout) :
    resolve {s with source := .inl "previous"} prior = .inr prior := rfl

/-- For a local step that deletes its source, the roots to lock are all output roots in order,
followed by the source root. -/
theorem local_input_locked_for_deletion (s : Step) (source : Layout) :
    lockRoots {s with source := .inr source, delete_source := true} =
      s.outputs.map Layout.root ++ [source.root] := rfl

/-- For a local step that keeps its source, the list of roots to lock consists exactly of its output
roots. -/
theorem local_read_only_locks_outputs (s : Step) (source : Layout) :
    lockRoots {s with source := .inr source, delete_source := false} =
      s.outputs.map Layout.root := by simp [lockRoots, StepConfig.outputs, StepConfig.outputLayouts]

end PhotoKeeper.App
