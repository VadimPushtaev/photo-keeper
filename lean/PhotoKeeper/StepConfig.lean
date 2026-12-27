import PhotoKeeper.Layout
import PhotoKeeper.ModifiedWindow

namespace PhotoKeeper

/-- A configured copy or organize step. Layouts may also be references into a host's
existing layout objects. This preserves their identity when returning the outputs. -/
structure StepConfig (layout : Type := Layout) (time : Type := Int) where
  kind : String
  source : String ⊕ layout
  destination : layout
  routes : List (String × layout) := []
  recursive : Bool := true
  date_source : String := "capture"
  delete_source : Bool := false
  window : Option (ModifiedWindow time) := none
  requests_per_second : Option String := none

namespace StepConfig

def kindAlias (kind : String) : Option String := if kind == "sort" then some "organize" else none

def normalizeKind (kind : String) : String := (kindAlias kind).getD kind

def outputLayouts (destination : α) (routes : List (κ × α)) : List α :=
  destination :: routes.map Prod.snd

def outputs (s : StepConfig layout time) : List layout :=
  outputLayouts s.destination s.routes

/-- An unrestricted step can reuse its entire input without inspecting the timestamps. -/
inductive Selection (α : Type) where
  | all
  | filtered (rows : List α) (missing : Nat)
  deriving DecidableEq, Repr

def selectRemoteFiles (window : Option (ModifiedWindow τ)) (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (rows : List α) : Option (Selection α) := do
  let some w := window | return .all
  let (kept, missing) ← w.select cmp stamp rows
  return .filtered kept missing

end PhotoKeeper.StepConfig
