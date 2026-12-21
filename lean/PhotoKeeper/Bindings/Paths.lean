import LeanPy.Attr
import Lean.Data.Json
import PhotoKeeper.Paths.Plan

namespace PhotoKeeper.Bindings
open LeanPy Paths

/- Python normalizes POSIX components and supplies its Unicode case fold. Both
spellings are octets so surrogate escapes survive lock-file round trips.
Use notation because lean.py reflects the argument type before unfolding abbreviations. -/
local notation "PathParts" => List (List Nat × List Nat)

def pathLayout (parts : PathParts) : Layout :=
  let bytes (xs : List Nat) : ByteArray := ⟨xs.toArray.map Nat.toUInt8⟩
  ⟨parts.map (fun (raw, folded) => (bytes raw, bytes folded)), none⟩

local notation "StepPaths" => (Option PathParts × List PathParts × Bool)

private def planStep (row : StepPaths) : PlanStep :=
  ⟨row.1.map pathLayout, row.2.1.map pathLayout, row.2.2⟩

@[python "first_plan_overlap"] def firstPlanOverlap (rows : List StepPaths) : Option Nat :=
  firstOverlap (rows.map planStep) [] 1

/-- Opaque across the boundary, including the individual accesses. -/
structure LockPlan where
  accesses : List PathAccess

@[python "plan_locks"] def planLocks (rows : List StepPaths) : LockPlan :=
  ⟨lockAccesses (rows.map planStep) []⟩

private def pathOctets (layout : Layout) : List Nat :=
  (Layout.joinParts layout.parts).data.toList.map UInt8.toNat

def modeName : AccessMode → String
  | .read => "read" | .publish => "publish" | .delete => "delete"

@[python "lock_entries"] def lockEntries (plan : LockPlan) : List (List Nat × String) :=
  plan.accesses.map fun a => (pathOctets a.layout, modeName a.mode)

/-- The on-disk mode is a JSON value. Older releases wrote booleans. -/
def recordMode (token : Lean.Json) : Option AccessMode :=
  match token with
  | .str "read" | .bool false => some .read
  | .str "delete" | .bool true => some .delete
  | .str "publish" => some .publish
  | _ => none

@[python "read_lock_entries"] def readLockEntries (rows : List (PathParts × String)) :
    Option LockPlan := do
  let accesses ← rows.mapM fun (parts, token) => do
    return PathAccess.mk (pathLayout parts) (← recordMode (← (Lean.Json.parse token).toOption))
  return ⟨accesses⟩

@[python "first_lock_conflict"] def firstLockConflict (plan active : LockPlan) : Option (List Nat) :=
  (firstConflict plan.accesses active.accesses).map (pathOctets ·.layout)

end PhotoKeeper.Bindings
