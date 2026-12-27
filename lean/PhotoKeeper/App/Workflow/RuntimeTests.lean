import PhotoKeeper.App.Workflow

namespace PhotoKeeper.App
def checkWorkflow : IO Unit := do
  let log ← IO.mkRef (#[] : Array String)
  let steps : List Step := [{kind := "copy", source := .inl "cloud:a", destination := ⟨[], none⟩},
    {kind := "copy", source := .inl "previous", destination := ⟨[], none⟩}]
  let totals ← runSteps (fun n _ _ => do
      log.modify (·.push s!"copy {n}")
      return (n, {copied := 1}))
    (fun earlier n => do
      log.modify (·.push s!"cleanup {n} after {earlier.size}")
      return {failed := 1}) steps
  unless (← log.get) == #["copy 1","copy 2","cleanup 1 after 0"] &&
      totals.failed == 1 && totals.copied == 2 do
    throw <| IO.userError "Unexpected copy/cleanup order or counters"
end PhotoKeeper.App
