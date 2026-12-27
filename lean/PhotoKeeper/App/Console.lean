import PhotoKeeper.Storage.Host
import Lean.Data.Json

namespace PhotoKeeper.App
open LeanPy.Python

abbrev hostText := Storage.pyPath

private def logBytes (level : String) (message : ByteArray) : IO Unit := do
  let logger ← (← import_ "logging").callMethod "getLogger" #[← Py.ofString "photo_keeper"]
  discard <| logger.callMethod level #[← hostText message]

def infoBytes := logBytes "info"
def errorBytes := logBytes "error"
def info (text : String) := infoBytes text.toUTF8
def warn (text : String) := logBytes "warning" text.toUTF8
def error (text : String) := errorBytes text.toUTF8

def interrupted (e : IO.Error) : Bool :=
  match e with
  | .interrupted .. => true
  | .userError msg => msg.startsWith "KeyboardInterrupt:"
  | _ => false

/-- Reserve an application error code for a diagnostic containing literal filename bytes. -/
def pathError (message : ByteArray) : IO.Error :=
  .otherError 0x504b (Lean.toJson (message.data.map UInt8.toNat)).compress

def report (err : IO.Error) : IO Unit := do
  if let .otherError 0x504b data := err then
    if let .ok (bytes : Array Nat) := Lean.Json.parse data >>= Lean.fromJson? then
      errorBytes ⟨bytes.map Nat.toUInt8⟩
      return
  error (toString err)

def stdout (text : String) : IO Unit := do
  discard <| (← import_ "builtins").callMethod "print" #[← Py.ofString text]

end PhotoKeeper.App
