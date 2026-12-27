import PhotoKeeper.Local.Copy
import PhotoKeeper.Remote.Provider

namespace PhotoKeeper.Local

inductive CleanupAction where | keep | mismatch | preview | remove
  deriving DecidableEq, Repr

/-- Deletion is considered only for upstream absence. Read the archive only after the raw copy matches. -/
def admit [Monad m] (present : Bool) (raw archive : m Bool) (dry : Bool) : m CleanupAction := do
  if present then return .keep
  if !(← raw) then return .mismatch
  if !(← archive) then return .mismatch
  return if dry then .preview else .remove

def cleanup (client : App.Client) (copies : Array Copy) (upstream : Remote.Presence) (dry : Bool) :
    IO App.Counts := do
  let mut counts : App.Counts := {}
  for c in copies do
    try
      Storage.checkPath c.rawRoot c.raw
      let present ← upstream.containsM (← Storage.folded c.relative) c.size ("sha256", c.digest)
        (Remote.digest client c.raw)
      match ← admit present (Storage.contentMatches c.rawRoot c.raw c.size c.digest)
                            (Storage.contentMatches c.archiveRoot c.archive c.size c.digest) dry with
      | .keep => pure ()
      | .mismatch => throw (IO.userError "Local input and output files no longer match.")
      | .preview =>
        App.infoBytes ("Would delete local input ".toUTF8 ++ c.raw)
        counts := {counts with rawDeletePlanned := counts.rawDeletePlanned+1}
      | .remove =>
        Storage.removeFile c.raw
        App.infoBytes ("Deleted local input ".toUTF8 ++ c.raw)
        counts := {counts with rawDeleted := counts.rawDeleted+1}
    catch e =>
      if App.interrupted e then throw e
      App.errorBytes ("Cannot delete raw file ".toUTF8 ++ c.raw ++ ": ".toUTF8 ++ Storage.errorBytes e)
      counts := {counts with failed := counts.failed+1}
  return counts

end PhotoKeeper.Local
