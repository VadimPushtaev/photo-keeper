import PhotoKeeper.Lock.Record

namespace PhotoKeeper.Lock
open LeanPy.Python Paths

private def stateDirectory : IO Py := do
  let path ← (← import_ "pathlib").getAttr "Path"
  let home ← path.callMethod "home" #[]
  home.callMethod "joinpath" #[← Py.ofString ".local/state/photo-keeper/locks"]

private def unlink (path : Py) : IO Unit := do
  try discard <| invoke "os" "unlink" #[path]
  catch err => unless missing err do throw err

private def inspect (path : Py) (proposed : Record) : IO Unit := do
  let handle ← try openHandle path false catch err =>
    if missing err then return else throw err
  try
    if ← acquire handle true false then unlink path
    else
      let active ← readRecord handle
      if proposed.name == active.name then
        throw (IO.userError s!"Chain {← Config.Host.reprText proposed.name} is already running.")
      if let some conflict := firstConflict proposed.accesses active.accesses then
        throw <| App.pathError (s!"Chain {← Config.Host.reprText active.name} is using an overlapping path: ".toUTF8 ++
          Layout.joinParts conflict.layout.parts)
  finally close handle

/-- Publish the active record while holding the registry mutex. Keep its file locked
until the caller's action completes, even after the registry mutex is released. -/
def withRecord (proposed : Record) (action : IO α) : IO α := do
  let dir ← stateDirectory
  let yes ← Py.ofBool true
  discard <| (← dir.getAttr "mkdir").callKw #[] #[("mode", ← Py.ofInt 0o700), ("parents", yes), ("exist_ok", yes)]
  let registry ← dir.callMethod "joinpath" #[← Py.ofString ".photo-keeper.lock"]
  let owned ← IO.mkRef (none : Option Py)
  try
    withHandle registry true fun handle => do
      discard <| acquire handle true true
      let iter ← dir.callMethod "glob" #[← Py.ofString ".photo-keeper-run-*"]
      let paths ← invoke "builtins" "list" #[iter]
      for p in ← Storage.sequence paths do inspect p proposed
      let file ← Storage.callKw "tempfile" "NamedTemporaryFile" #[]
        #[("mode", ← Py.ofString "w"), ("encoding", ← Py.ofString "utf-8"), ("dir", dir),
          ("prefix", ← Py.ofString ".photo-keeper-run-"), ("delete", ← Py.ofBool false)]
      owned.set (some file)
      discard <| acquire file true true
      writeRecord proposed file
    action
  finally
    if let some file ← owned.get then
      try unlink (← file.getAttr "name") finally close file

def withRoots (roots : List ByteArray) (action : IO α) : IO α := do
  match roots with
  | [] => action
  | root :: rest =>
    withHandle (← App.hostText (Layout.joinPart root ".photo-keeper.lock".toUTF8)) true fun handle => do
      unless ← acquire handle false false do
        throw <| App.pathError ("Another copy run is using ".toUTF8 ++ root ++ ".".toUTF8)
      withRoots rest action

end PhotoKeeper.Lock
