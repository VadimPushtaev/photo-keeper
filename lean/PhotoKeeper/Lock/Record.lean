import PhotoKeeper.Lock.Handle
import PhotoKeeper.Config.Host
import PhotoKeeper.Paths.Access

namespace PhotoKeeper.Lock
open LeanPy.Python Paths

def modeName : AccessMode → String
  | .read => "read" | .publish => "publish" | .delete => "delete"

/-- Older releases encode a shared reader as false and an exclusive access as true. -/
def recordMode : Lean.Json → Option AccessMode
  | .str "read" | .bool false => some .read
  | .str "delete" | .bool true => some .delete
  | .str "publish" => some .publish
  | _ => none

structure Record where
  name : String
  accesses : List PathAccess

private def get (seq : Py) (i : Nat) : IO Py := do seq.getItem (← Py.ofInt i)
private def pair (seq : Py) : IO Bool := do
  unless (← seq.typeName) == "list" do return false
  return (← seq.length) == 2

def readRecord (handle : Py) : IO Record := do
  let row ← try invoke "json" "load" #[handle] catch err =>
    if Storage.exceptionIs err "JSONDecodeError" || Storage.exceptionIs err "UnicodeDecodeError" then
      throw (IO.userError "Invalid active lock record.")
    throw err
  unless ← pair row do throw (IO.userError "Invalid active lock record.")
  let name ← get row 0
  let entries ← get row 1
  unless (← name.typeName) == "str" && (← entries.typeName) == "list" do
    throw (IO.userError "Invalid active lock record.")
  let mut items := #[]
  for entry in ← Storage.sequence entries do
    unless ← pair entry do throw (IO.userError "Invalid path in active lock record.")
    let path ← get entry 0
    unless (← path.typeName) == "str" do throw (IO.userError "Invalid path in active lock record.")
    let token ← (← invoke "json" "dumps" #[← get entry 1]).toString'
    let some mode := (Lean.Json.parse token).toOption.bind recordMode
      | throw (IO.userError "Unknown access mode in active lock record.")
    items := items.push ⟨← Config.Host.pathParts (← Storage.fromPath path), mode⟩
  return ⟨← name.toString', items.toList⟩

def writeRecord (record : Record) (handle : Py) : IO Unit := do
  let entries ← record.accesses.toArray.mapM fun access => do
    let path ← App.hostText (Layout.joinParts access.layout.parts)
    Py.ofList #[path, ← Py.ofString (modeName access.mode)]
  let row ← Py.ofList #[← Py.ofString record.name, ← Py.ofList entries]
  discard <| invoke "json" "dump" #[row, handle]
  discard <| handle.callMethod "flush" #[]

end PhotoKeeper.Lock
