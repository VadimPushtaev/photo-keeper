import PhotoKeeper.Paths.Access

namespace PhotoKeeper.Paths

/-- A missing source refers to the previous step's outputs. -/
structure PlanStep where
  source : Option Layout
  outputs : List Layout
  deleteSource : Bool

/-- Config validation protects explicit local sources and outputs of earlier steps.
Routes within the same step may intentionally nest under the main destination. -/
def firstOverlap : List PlanStep → List Layout → Nat → Option Nat
  | [], _, _ => none
  | step :: rest, guarded, number =>
    let inputs := (step.source.filter isAbsolute).toList ++ guarded
    if step.outputs.any (fun out => inputs.any out.overlaps) then some number
    else firstOverlap rest (step.outputs ++ inputs) (number + 1)

def lockAccesses : List PlanStep → List Layout → List PathAccess
  | [], _ => []
  | step :: rest, previous =>
    let sources := step.source.elim previous List.singleton
    let mode := if step.deleteSource then AccessMode.delete else .read
    step.outputs.map (⟨·, .publish⟩) ++ sources.map (⟨·, mode⟩) ++ lockAccesses rest step.outputs

end PhotoKeeper.Paths
