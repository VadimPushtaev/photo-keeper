import LeanPy.Python
import PhotoKeeper.Layout.Folders
import Lean.Data.Json

namespace PhotoKeeper.Layout
open LeanPy.Python
open Lean (toJson fromJson? Json)

/-- The caller owns the error slot for this walk, including errors raised while entering Python. -/
private def fileSystem (query : Py) (onFailure : IO.Ref (IO Py)) : FileSystem := Id.run do
  let ask := fun (path : Name) (pattern : String) => do
    let lookup : IO (Except Py String) := do
      let reply ← query.call #[← Py.ofBytes path, ← Py.ofString pattern]
      if (← reply.typeName) == "str" then return .ok (← reply.toString')
      return .error reply
    match ← lookup.toBaseIO with
    | .ok (.ok text) => pure text
    | .ok (.error exc) => onFailure.set (pure exc) *> throw WalkError.host
    | .error err => onFailure.set (throw err) *> throw WalkError.host
  return {
    kind := fun path => do
      match ← ask path "" with
      | "directory" => return .directory
      | "symlink" => return .symlink
      | "other" => return .other
      | _ => throw .host
    entries := fun path pattern => do
      let text ← ask path pattern
      let .ok rows := Json.parse text >>= fromJson? (α := Array (String × Option Nat))
        | throw .host
      return rows.map fun (name, err) => (name.toUTF8, err)
  }

private instance : Lean.ToJson ByteArray := ⟨fun b => toJson (b.data.map UInt8.toNat)⟩
deriving instance Lean.ToJson for WalkError

def foldersPy (layout : PhotoKeeper.Layout) : IO (Array Folder × Option Py) := do
  init ()
  let query ← (← import_ "photo_keeper._layout_fs").getAttr "query"
  let failure ← IO.mkRef (throw (IO.userError "Unexpected filesystem callback result") : IO Py)
  let result ← (folders layout (fileSystem query failure)).toBaseIO
  match result with
  | .ok rows => return (rows, none)
  | .error .host => return (#[], some (← (← failure.get)))
  | .error err => return (#[], some (← Py.ofString (toJson err).compress))

end PhotoKeeper.Layout
