import LeanPy.Python

namespace PhotoKeeper.Bindings.RemoteIO
open LeanPy.Python

inductive Failure where
  | message (text : String)
  | file (error : Py)
  | os (error : Py)
  | fatal (error : Py)

abbrev Run := ExceptT Failure IO

structure Effects where
  host : Py
  attempt : Py

def item (p : Py) (i : Nat) : IO Py := do p.getItem (← Py.ofInt i)

def Effects.apply (e : Effects) (method : Py) (args : Array Py) : Run Py := do
  let reply ← e.attempt.call (#[method] ++ args)
  let status ← (← item reply 0).toInt
  let value ← item reply 1
  match status with
  | 0 => return value
  | 1 => throw (.file value)
  | 2 => throw (.os value)
  | _ => throw (.fatal value)

def Effects.ask (e : Effects) (name : String) (args : Array Py := #[]) : Run Py := do
  e.apply (← e.host.getAttr name) args

def Effects.notify (e : Effects) (name : String) (args : Array Py := #[]) : Run Unit :=
  discard (e.ask name args)

def Failure.describe : Failure → Run Py
  | .message text => Py.ofString text
  | .file error | .os error => pure error
  | .fatal error => throw (.fatal error)

def number (p : Py) : IO Int := do
  let some i := (← p.str).toInt? | throw (IO.userError "Expected an integer")
  return i

def sequence (p : Py) : IO (Array Py) := do
  (Array.range (← p.length).toNat).mapM (item p)

def optional (p : Py) : IO (Option Py) := do
  return if ← p.is_ (← Py.none ()) then none else some p

def checked {α} : Except String α → Run α
  | .ok value => pure value
  | .error msg => throw (.message msg)

def withHost (action : Effects → Run Py) : IO Py := do
  init ()
  let attempt ← (← import_ "photo_keeper.remote.effects").getAttr "attempt"
  Py.fromLeanCallable fun args => do
    let some host := args[0]? | throw (IO.userError "Missing remote I/O adapter")
    -- A signal can arrive while entering Python, before the host's attempt function runs.
    let outcome ← try (action ⟨host, attempt⟩).run catch err =>
      if let .userError text := err then
        if let some detail := text.dropPrefix? "KeyboardInterrupt: " then
          let interrupt ← (← import_ "builtins").getAttr "KeyboardInterrupt"
          pure (.error (.fatal (← interrupt.call #[← Py.ofString detail.toString])))
        else throw err
      else throw err
    match outcome with
    | .ok value => pure value
    | .error (.file ex) | .error (.os ex) | .error (.fatal ex) => pure ex
    | .error (.message msg) =>
      let exception ← (← import_ "photo_keeper.errors").getAttr "KeeperError"
      exception.call #[← Py.ofString msg]

def callable (action : Effects → Run Unit) : IO Py :=
  withHost fun e => do action e; Py.none ()

end PhotoKeeper.Bindings.RemoteIO
