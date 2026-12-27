import LeanPy.Python

namespace PhotoKeeper.App
open LeanPy.Python

/-- Filenames may have surrogate-escaped bytes that cannot be represented in a Lean String. -/
def hostText (bytes : ByteArray) : IO Py := do
  (← Py.ofBytes bytes).callMethod "decode" #[← Py.ofString "utf-8", ← Py.ofString "surrogatepass"]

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

def stdout (text : String) : IO Unit := do
  discard <| (← import_ "builtins").callMethod "print" #[← Py.ofString text]

end PhotoKeeper.App
