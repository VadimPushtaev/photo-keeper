import PhotoKeeper.App.Locks
import PhotoKeeper.Local.Cleanup
import PhotoKeeper.Remote.Cleanup
import PhotoKeeper.Remote.ListFiles

namespace PhotoKeeper.App

/-- Only the copy phase has the evidence needed to construct a cleanup candidate. -/
inductive Input
  | remote (source : String) (listing : Remote.Listing)
  | localFiles (layouts : List Layout) (copies : Array Local.Copy)

structure Executed where
  client : Client
  step : Step
  input : Input

def Executed.snapshot (r : Executed) (dry : Bool) : IO Remote.Listing :=
  match r.input with
  | .remote name saved =>
    if dry then pure saved else Remote.listFiles r.client name r.step.recursive
  | .localFiles sources _ => Local.snapshot sources r.step.recursive

private def copyStep (cfg : Option ByteArray) (dry : Bool) (count slot : Nat)
    (step : Step) (source : Source) : IO (Executed × Counts) := do
  infoBytes (s!"Step {slot}/{count}: {step.kind} to ".toUTF8 ++ Layout.joinParts step.destination.parts)
  let client : Client := {config := cfg, rate := step.requests_per_second}
  match source with
  | .inl name =>
    let rows ← Remote.listFiles client name step.recursive
    let counts ← Remote.copy client name step rows dry
    return (⟨client, step, .remote name rows⟩, counts)
  | .inr layouts =>
    let (counts, copies) ← Local.copy client step layouts dry
    return (⟨client, step, .localFiles layouts copies⟩, counts)

private def cleanStep (dry : Bool) (earlier : Array Executed) (run : Executed) : IO Counts := do
  unless run.step.delete_source do return {}
  let inputs ← earlier.mapM (·.snapshot dry)
  let upstream := Remote.Listing.presence inputs.toList
  match run.input with
  | .remote name _ => Remote.cleanup run.client name run.step (← run.snapshot dry) upstream dry
  | .localFiles _ copies => Local.cleanup run.client copies upstream dry

def runChain (cfg : Option ByteArray) (chain : Chain) (dry : Bool) : IO Counts := do
  if chain.steps.isEmpty then
    throw <| IO.userError "Chain requires at least one step with a source and destination."
  withChainLocks chain dry <|
    runSteps (copyStep cfg dry chain.steps.length) (cleanStep dry) chain.steps

end PhotoKeeper.App
