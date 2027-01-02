import PhotoKeeper.Lock.Registry

namespace PhotoKeeper.Remote.Staging
open LeanPy.Python (Py)

private def stagePrefix := ".photo-keeper-stage-"

/-- Bind a local lock to the exact destination directory. Never take a deletion
path from a record, and reject a symlink or a replacement directory. -/
private def identity (path : Py) : IO String := do
  let info ← Storage.call "os" "lstat" #[path]
  unless ← (← Storage.call "stat" "S_ISDIR" #[← info.getAttr "st_mode"]).toBool do
    throw (IO.userError "Expected a staging directory")
  let ino ← (← Storage.call "builtins" "str" #[← info.getAttr "st_ino"]).toString'
  return s!"{← Storage.hexPath path} {ino}"

private def remove (path record : Py) : IO Unit := do
  discard <| Storage.call "shutil" "rmtree" #[path]
  discard <| record.callMethod "unlink" #[]

/-- Only a registered batch can be reclaimed. The record remains locked through
removal, including when a second cleaner already opened the same file. -/
private def inspect (root : ByteArray) (record : Py) (cutoff : Int) : IO Unit := do
  Lock.withHandle record false fun handle => do
    unless ← Lock.acquire handle true false do return
    let stat ← Storage.call "os" "fstat" #[← handle.callMethod "fileno" #[]]
    if (← (← stat.getAttr "st_mtime_ns").toInt) > cutoff then return
    let name ← Storage.fromPath (← record.getAttr "name")
    let path ← Storage.pyPath (Storage.join root name)
    let expected ← (← handle.callMethod "read" #[]).toString'
    unless expected.startsWith ((← Storage.hexPath path) ++ " ") do return
    unless expected == (← identity path) do return
    remove path record
    App.infoBytes ("Removed abandoned download directory ".toUTF8 ++ Storage.join root name)

def cleanup (root : ByteArray) : IO Unit := do
  let dir ← Lock.stateDirectory
  let records ← dir.callMethod "glob" #[← Py.ofString (stagePrefix ++ "*")]
  let cutoff := (← (← Storage.call "time" "time_ns" #[]).toInt) - 86400 * 1000000000
  for record in ← Storage.sequence (← Storage.call "builtins" "list" #[records]) do
    try inspect root record cutoff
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
      discard <| handle.callMethod "write" #[← Py.ofString (← identity path)]
      discard <| handle.callMethod "flush" #[]
      action staging (← handle.callMethod "fileno" #[])
    finally
      discard <| temp.callMethod "cleanup" #[]
      discard <| record.callMethod "unlink" #[]
  finally Lock.close handle

end PhotoKeeper.Remote.Staging
