import PhotoKeeper.Remote.Archive

namespace PhotoKeeper.Remote

structure Plan where
  layout : Layout
  mode : Dating
  window : Option (ModifiedWindow Bindings.HostTime)
  batchSize : Nat

def Plan.batchCount (p : Plan) (count : Nat) := (count + p.batchSize - 1) / p.batchSize

def Plan.batch (p : Plan) (rows : Array α) (slot : Nat) :=
  rows.extract (slot * p.batchSize) ((slot + 1) * p.batchSize)

inductive Admission where
  | keep | preview | delete
  deriving DecidableEq, Repr

def admission (verified absent dryRun : Bool) : Admission :=
  if verified && absent then (if dryRun then .preview else .delete) else .keep

end PhotoKeeper.Remote
