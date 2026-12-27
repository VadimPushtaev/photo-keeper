import PhotoKeeper.App.Types

namespace PhotoKeeper.App

abbrev Source := String ⊕ List Layout

def resolve (step : Step) (previous : List Layout) : Source :=
  match step.source with
  | .inr layout => .inr [layout]
  | .inl "previous" => .inr previous
  | .inl remote => .inl remote

def lockRoots (step : Step) : List (List Layout.Name) :=
  step.outputs.map Layout.root ++
    match step.delete_source, step.source with
    | true, .inr localLayout => [localLayout.root]
    | _, _ => []

/-- A cleanup failure stops later cleanup passes; earlier copy failures remain in the
summary while independently verified archive copies can still be considered. -/
def cleanupPass [Monad m] (clean : Array α → α → m Counts) (earlier : Array α)
    (counts : Counts) : List α → m Counts
  | [] => pure counts
  | run :: rest => do
    let change ← clean earlier run
    let total := counts.add change
    if change.failed != 0 then return total
    cleanupPass clean (earlier.push run) total rest

def runSteps [Monad m]
    (execute : Nat → Step → Source → m (α × Counts)) (clean : Array α → α → m Counts)
    (steps : List Step) : m Counts := do
  let mut previous := []
  let mut runs := #[]
  let mut total := {}
  for step in steps do
    let (run, counts) ← execute (runs.size + 1) step (resolve step previous)
    runs := runs.push run
    total := total.add counts
    previous := step.outputs
  cleanupPass clean #[] total runs.toList

def Counts.summary (c : Counts) (name : String) (dry : Bool) : String :=
  (if dry then "Dry run " else "Run ") ++ name ++ ": " ++
  s!"copied={c.copied}, unchanged={c.unchanged}, planned={c.planned}, " ++
  s!"sorted={c.sorted}, sort_unchanged={c.sortUnchanged}, sort_planned={c.sortPlanned}, " ++
  s!"source_deleted={c.sourceDeleted}, raw_deleted={c.rawDeleted}, " ++
  s!"source_delete_planned={c.sourceDeletePlanned}, raw_delete_planned={c.rawDeletePlanned}, " ++
  s!"failed={c.failed}."

end PhotoKeeper.App
