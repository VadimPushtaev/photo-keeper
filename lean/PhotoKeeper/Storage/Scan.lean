import PhotoKeeper.Layout.Scan
import PhotoKeeper.Storage.Host
import Lean.Data.Json

namespace PhotoKeeper.Storage
open LeanPy.Python

structure Entry where
  name : ByteArray
  kind : String
  errno : Nat

def entries (path : ByteArray) (pattern : String := "") : IO (Array Entry) := do
  let json ← (← call "photo_keeper._directory_io" "scandir" #[← Py.ofBytes path, ← Py.ofString pattern]).toString'
  let rows : Array (String × (String × Nat)) ← IO.ofExcept (Lean.Json.parse json >>= Lean.fromJson?)
  return rows.map fun (hex, kind, number) => ⟨fromHex hex, kind, number⟩

private def fileKind (p : ByteArray) : IO Layout.FileKind := do
  let info ← try Storage.call "os" "lstat" #[← pyPath p] catch e =>
    if exceptionIs e "FileNotFoundError" || exceptionIs e "NotADirectoryError" ||
        exceptionIs e "ValueError" || (toString e).contains "[Errno 40]" then return .other else throw e
  let mode ← info.getAttr "st_mode"
  if ← (← call "stat" "S_ISLNK" #[mode]).toBool then return .symlink
  if ← (← call "stat" "S_ISDIR" #[mode]).toBool then return .directory
  return .other

private def disk (failure : IO.Ref (Option IO.Error)) (op : IO α) : Layout.Disk α := do
  match ← op.toBaseIO with
  | .ok value => return value
  | .error e => failure.set (some e); throw .host

def entryError (path : ByteArray) (number : Nat) : IO IO.Error := do
  let reason ← (← call "os" "strerror" #[← Py.ofInt number]).toString'
  return pathError (s!"[Errno {number}] {reason}: '".toUTF8 ++ path ++ "'".toUTF8)

def folders (layout : Layout) : IO (Array Layout.Folder) := do
  let failure ← IO.mkRef (Option.none : Option IO.Error)
  let fs : Layout.FileSystem := {
    kind := fun p => disk failure (fileKind p)
    entries := fun p pattern => disk failure do
      return (← entries p pattern).filterMap fun e =>
        if e.errno != 0 then some (e.name, some e.errno)
        else if e.kind == "directory" then some (e.name, none)
        else none
  }
  match ← (Layout.folders layout fs).toBaseIO with
  | .ok rows => return rows
  | .error (.os n p) => throw (← entryError p n)
  | .error (.symlink p) => throw (pathError ("Refusing destination symlink: ".toUTF8 ++ p))
  | .error .escape => throw (IO.userError "Destination path escapes the configured root.")
  | .error .baseMismatch => throw (IO.userError "Layout path is not relative to its base")
  | .error .host => throw ((← failure.get).getD (IO.userError "Directory read failed"))

end PhotoKeeper.Storage
