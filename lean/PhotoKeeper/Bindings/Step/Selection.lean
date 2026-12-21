import PhotoKeeper.StepConfig

namespace PhotoKeeper.Bindings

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

def windowError (window : Option (ModifiedWindow HostTime)) : Option String := do
  let w ← window
  if w.modified_from.2.2.isNone || w.modified_before.2.2.isNone then
    return "window boundaries must be TOML datetimes with UTC offsets."
  if compareHostTime w.modified_from w.modified_before != some .lt then
    return "window modified_from must precede modified_before."
  none

def selectIndices (window : Option (ModifiedWindow HostTime)) (stamps : List (Option HostTime)) :
    Option (Option (List Nat) × Nat) := do
  match ← StepConfig.selectRemoteFiles window compareHostTime
      (fun row => row.1.map listingTime) stamps.zipIdx with
  | .all => return (none, 0)
  | .filtered rows missing => return (some (rows.map Prod.snd), missing)

end PhotoKeeper.Bindings
