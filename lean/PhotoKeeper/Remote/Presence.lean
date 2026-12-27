import Std.Data.HashMap
import Std.Data.HashSet

namespace PhotoKeeper.Remote

abbrev Checksum := String × String

/-- Names have already undergone the filesystem host's Unicode case fold. -/
structure Presence where
  names : Std.HashSet String := {}
  bySize : Std.HashMap Int (List (Option Checksum)) := {}

/-- The caller traverses the snapshots backwards so each bucket has listing order. -/
def Presence.prepend (p : Presence) (name : String) (size : Int) (sum : Option Checksum) : Presence :=
  ⟨p.names.insert name, p.bySize.insert size (sum :: p.bySize.getD size [])⟩

def readSum [Monad m] (digest : String → m String) (known : List Checksum) (kind : String) :
    m (String × List Checksum) := do
  if let some actual := known.lookup kind then return (actual, known)
  let actual ← digest kind
  return (actual, (kind, actual) :: known)

/-- Scan directly in listing order. A query reads each extra algorithm at most once. -/
def matchesUpstream [Monad m] (digest : String → m String) (known : List Checksum) :
    List (Option Checksum) → m Bool
  | [] => pure false
  | none :: _ => pure true
  | some (kind, expected) :: rest => do
    let (actual, known) ← readSum digest known kind
    if actual == expected then return true
    matchesUpstream digest known rest

def Presence.containsM [Monad m] (p : Presence) (name : String) (size : Int)
    (sum : Checksum) (digest : String → m String) : m Bool :=
  if p.names.contains name || p.bySize.contains (-1) then pure true
  else matchesUpstream digest [sum] (p.bySize.getD size [])

end PhotoKeeper.Remote
