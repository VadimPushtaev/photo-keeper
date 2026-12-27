import PhotoKeeper.App.Console

namespace PhotoKeeper.Lock
open LeanPy.Python

abbrev invoke := Storage.call

def openHandle (path : Py) (create : Bool) : IO Py := do
  invoke "photo_keeper._lock_host" "open_lock" #[path, ← Py.ofBool create]

def acquire (handle : Py) (exclusive wait : Bool) : IO Bool := do
  (← invoke "photo_keeper._lock_host" "acquire"
    #[handle, ← Py.ofBool exclusive, ← Py.ofBool wait]).toBool

def close (handle : Py) : IO Unit := do discard <| handle.callMethod "close" #[]

def withHandle (path : Py) (create : Bool) (action : Py → IO α) : IO α := do
  let handle ← openHandle path create
  try action handle finally close handle

def missing (err : IO.Error) : Bool :=
  match err with
  | .noFileOrDirectory .. => true
  | .userError msg => msg.startsWith "FileNotFoundError:"
  | _ => false

end PhotoKeeper.Lock
