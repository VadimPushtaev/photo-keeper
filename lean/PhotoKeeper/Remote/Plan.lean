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

inductive CopyAction (path : Type) where
  | unchanged (existing : path)
  | previewTarget
  | previewCapture (precision : String)
  | download
  deriving DecidableEq, Repr

def planCopy (mode : Dating) (existing : Option path) (dryRun : Bool) : CopyAction path :=
  match existing, dryRun, mode with
  | some file, _, _ => .unchanged file
  | none, false, _ => .download
  | none, true, .captureYear => .previewCapture "year"
  | none, true, .captureMonth => .previewCapture "date"
  | none, true, _ => .previewTarget

inductive Admission (path : Type) where
  | keep
  | preview (verified : path)
  | delete (verified : path)
  deriving DecidableEq, Repr

/-- Only query upstream once there is a verified local copy. -/
def admission [Monad m] (verified : Option path) (present : path → m Bool)
    (dryRun : Bool) : m (Admission path) := do
  let some file := verified | return .keep
  if ← present file then return .keep
  if dryRun then return .preview file
  return .delete file

end PhotoKeeper.Remote
