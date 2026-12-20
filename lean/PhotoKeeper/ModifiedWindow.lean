import PhotoKeeper.RemoteFile

namespace PhotoKeeper

structure ModifiedWindow (time : Type := Int) where
  modified_from : time
  modified_before : time

namespace ModifiedWindow

/-- A partial comparison accommodates hosts where a naive and an aware date cannot be ordered. -/
def includes (w : ModifiedWindow τ) (compareTime : τ → τ → Option Ordering) (stamp : τ) :
    Option Bool := do
  if (← compareTime stamp w.modified_from) == .lt then return false
  return (← compareTime stamp w.modified_before) == .lt

/-- The accumulator is reversed once; large remote listings use constant stack space. -/
def collect (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering) (stamp : α → Option τ) :
    List α → List α → Nat → Option (List α × Nat)
  | [], kept, missing => some (kept.reverse, missing)
  | row :: rest, kept, missing => do
    match stamp row with
    | none => w.collect cmp stamp rest kept (missing + 1)
    | some t =>
      if ← w.includes cmp t then w.collect cmp stamp rest (row :: kept) missing
      else w.collect cmp stamp rest kept missing

def select (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering) (stamp : α → Option τ)
    (rows : List α) := w.collect cmp stamp rows [] 0

def selectFiles (w : ModifiedWindow τ) (compareTime : τ → τ → Option Ordering)
    (rows : List (RemoteFile τ)) :=
  w.select compareTime RemoteFile.modified rows

end PhotoKeeper.ModifiedWindow
