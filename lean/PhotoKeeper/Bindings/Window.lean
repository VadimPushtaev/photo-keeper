import Lean.Data.Json
import LeanPy.Attr
import PhotoKeeper.ModifiedWindow

namespace PhotoKeeper.Bindings
open LeanPy

derive_python RemoteFile, ModifiedWindow

/-- Wall-clock microseconds, timezone identity, and optional UTC offset in microseconds. -/
abbrev HostTime := Int × Nat × Option Int

/-- Python sends zone zero for a naive datetime. Only remote listing timestamps
use UTC as their implicit timezone. One is reserved for that synthetic UTC zone. -/
def listingTime (t : HostTime) : HostTime :=
  if t.2.1 == 0 then (t.1, 1, some 0) else t

def compareHostTime (a b : HostTime) : Option Ordering :=
  if a.2.1 == b.2.1 then some (compare a.1 b.1)
  else match a.2.2, b.2.2 with
    | some x, some y => some (compare (a.1 - x) (b.1 - y))
    | none, none => some (compare a.1 b.1)
    | _, _ => none

/-- The concrete type is opaque to lean.py. Its value class owns the per-thread handle. -/
def WindowBounds := ModifiedWindow HostTime

@[python "make_window_bounds"] def makeBounds
    (start stop : Int × Nat × Option Int) : WindowBounds :=
  ModifiedWindow.mk start stop

@[python "window_includes"] def includes (w : WindowBounds)
    (stamp : Int × Nat × Option Int) : Option Bool :=
  ModifiedWindow.includes w compareHostTime (listingTime stamp)

def selectIndices (w : WindowBounds) (stamps : List (Option HostTime)) : Option (List Nat × Nat) := do
  let (rows, missing) ← ModifiedWindow.select w compareHostTime (fun row => row.1.map listingTime) stamps.zipIdx
  return (rows.map Prod.snd, missing)

/-- Transfer a whole listing in one string instead of allocating each nested timestamp via ctypes. -/
@[python "window_select"] def select_rows (w : WindowBounds) (stamps : String) :
    IO (Option (List Nat × Nat)) := do
  let rows ← IO.ofExcept (Lean.Json.parse stamps >>= Lean.fromJson?)
  return selectIndices w rows

end PhotoKeeper.Bindings
