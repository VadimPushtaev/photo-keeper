import Lean.Data.Json
import PhotoKeeper.Bindings.Step.Selection
import PhotoKeeper.Remote.Presence

namespace PhotoKeeper.Remote

/-- Python normalizes host datetimes once, retaining the local calendar fields for filing. -/
structure Stamp where
  time : Bindings.HostTime
  year : Int
  month : Int
  iso : String
  deriving Lean.FromJson

structure Listed extends RemoteFile Stamp where
  folded : String

structure Listing where
  rows : Array Listed

structure Input where
  path : Array Nat
  folded : String
  size : Int
  modified : Option Stamp
  checksum : Option Checksum
  deriving Lean.FromJson

/-- Discard each intermediate JSON tree before decoding the next part of the listing. -/
def decodeChunks [Lean.FromJson α] (chunks : List String) (decode : α → Except String β) :
    Except String (Array β) := do
  let mut result := #[]
  for chunk in chunks do
    let rows : Array α ← Lean.Json.parse chunk >>= Lean.fromJson?
    for row in rows do
      result := result.push (← decode row)
  return result

def Listing.read (chunks : List String) : Except String Listing := do
  let rows ← decodeChunks chunks fun (r : Input) =>
    pure (⟨⟨⟨r.path.map Nat.toUInt8⟩, r.size, r.modified, r.checksum⟩, r.folded⟩ : Listed)
  return ⟨rows⟩

def Listing.presence (listings : List Listing) : Presence :=
  listings.foldr (fun l p => l.rows.foldr (fun r p => p.prepend r.folded r.size r.checksum) p) {}

def Listed.timestamp (r : Listed) := r.modified.map fun s => Bindings.listingTime s.time

def Listing.select (l : Listing) (window : Option (ModifiedWindow Bindings.HostTime)) :
    Option (Array Listed × Nat) := do
  if let some w := window then
    let (kept, missing) ← w.select Bindings.compareHostTime
      Listed.timestamp l.rows.toList
    return (kept.toArray, missing)
  return (l.rows, 0)

end PhotoKeeper.Remote
