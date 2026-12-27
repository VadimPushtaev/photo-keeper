import Std.Data.HashMap
import Std.Data.HashSet

namespace PhotoKeeper.Remote

abbrev Checksum := String × String

/-- Names have already undergone the filesystem host's Unicode case fold. -/
structure Presence where
  names : Std.HashSet String := {}
  bySize : Std.HashMap Int (Array (Option Checksum)) := {}

def Presence.add (p : Presence) (name : String) (size : Int) (sum : Option Checksum) : Presence :=
  ⟨p.names.insert name, p.bySize.insert size ((p.bySize.getD size #[]).push sum)⟩

inductive Match where
  | present
  | absent
  | hash (kind : String)
  deriving DecidableEq, Repr

/-- Request additional local hashes in listing order, only until a match is certain. -/
def compareSums (known : List Checksum) : List (Option Checksum) → Match
  | [] => .absent
  | none :: _ => .present
  | some (kind, expected) :: rest =>
    match known.lookup kind with
    | none => .hash kind
    | some actual => if actual == expected then .present else compareSums known rest

def Presence.check (p : Presence) (name : String) (size : Int) (known : List Checksum) : Match :=
  if p.names.contains name || p.bySize.contains (-1) then .present
  else compareSums known (p.bySize.getD size #[]).toList

/-- Each request adds a previously unknown algorithm. A size bucket bounds the number
of different algorithms it can contain. Exhaustion conservatively retains the source. -/
def resolve [Monad m] (p : Presence) (name : String) (size : Int) (digest : String → m String) :
    Nat → List Checksum → m Bool
  | 0, _ => pure true
  | fuel + 1, known => do
    match p.check name size known with
    | .present => return true
    | .absent => return false
    | .hash kind => resolve p name size digest fuel ((kind, ← digest kind) :: known)

def Presence.containsM [Monad m] (p : Presence) (name : String) (size : Int)
    (sum : Checksum) (digest : String → m String) : m Bool :=
  resolve p name size digest ((p.bySize.getD size #[]).size + 1) [sum]

end PhotoKeeper.Remote
