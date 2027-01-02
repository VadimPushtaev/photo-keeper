import PhotoKeeper.Remote.Staging
import PhotoKeeper.Lock.Registry

namespace PhotoKeeper.Remote.Staging
open LeanPy.Python (Py)

private def directoryInode (path : Py) : IO (Option String) := do
  let info ← Storage.call "os" "lstat" #[path]
  unless ← (← Storage.call "stat" "S_ISDIR" #[← info.getAttr "st_mode"]).toBool do
    return none
  return some (← (← Storage.call "builtins" "str" #[← info.getAttr "st_ino"]).toString')

private def modifiedNs (handle : Py) : IO Int := do
  let stat ← Storage.call "os" "fstat" #[← handle.callMethod "fileno" #[]]
  (← stat.getAttr "st_mtime_ns").toInt

/-- Derive the path from the configured root and the scanned basename. Hold
the lock until both the abandoned directory and its record are gone. -/
private def inspect (root name : ByteArray) (record : Py) (now : Int) : IO Unit := do
  Lock.withHandle record false fun handle => do
    let path ← Storage.pyPath (Storage.join root name)
    let locked ← Lock.acquire handle true false
    unless ← mayRemove now locked (modifiedNs handle)
        (do (← handle.callMethod "read" #[]).toString') (← Storage.hexPath path)
        (directoryInode path) do return
    discard <| Storage.call "shutil" "rmtree" #[path]
    discard <| record.callMethod "unlink" #[]
    App.infoBytes ("Removed abandoned download directory ".toUTF8 ++ Storage.join root name)

def cleanup (root : ByteArray) : IO Unit := do
  let dir ← Lock.stateDirectory
  let registry ← Storage.fromPath (← Storage.call "os" "fspath" #[dir])
  let now ← (← Storage.call "time" "time_ns" #[]).toInt
  for entry in ← Storage.entries registry do
    unless candidate entry do continue
    let record ← dir.callMethod "joinpath" #[← Storage.pyPath entry.name]
    try inspect root entry.name record now
    catch err =>
      if App.interrupted err then throw err
      unless Lock.missing err do App.warn s!"Skipping staging cleanup: {err}"

/-- Publish ownership before starting a writer. An empty or incomplete record
never authorizes deletion. Keep the record for retry if removal fails. -/
def withDirectory (root : ByteArray) (action : ByteArray → Py → IO α) : IO α := do
  let temp ← Storage.callKw "tempfile" "TemporaryDirectory" #[]
    #[("dir", ← Storage.pyPath root), ("prefix", ← Py.ofString stagePrefix)]
  let path ← temp.getAttr "name"
  let staging ← Storage.fromPath path
  let record ← (← Lock.stateDirectory).callMethod "joinpath" #[← Storage.pyPath (Storage.name staging)]
  let handle ← Storage.call "builtins" "open" #[record, ← Py.ofString "x+"]
  try
    unless ← Lock.acquire handle true true do throw (IO.userError "Cannot lock staging directory")
    try
      let some ino ← directoryInode path | throw (IO.userError "Expected a staging directory")
      discard <| handle.callMethod "write" #[← Py.ofString (identity (← Storage.hexPath path) ino)]
      discard <| handle.callMethod "flush" #[]
      action staging (← handle.callMethod "fileno" #[])
    finally
      discard <| temp.callMethod "cleanup" #[]
      discard <| record.callMethod "unlink" #[]
  finally Lock.close handle

end PhotoKeeper.Remote.Staging
