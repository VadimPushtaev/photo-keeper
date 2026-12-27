import PhotoKeeper.Bindings.Step.Selection
import PhotoKeeper.Remote.Presence

namespace PhotoKeeper.Remote

/-- Local calendar fields choose the archive folder. The instant is used for window comparisons. -/
structure Stamp where
  time : Bindings.HostTime
  year : Int
  month : Int
  iso : String

structure Listed extends RemoteFile Stamp where
  folded : String

structure Listing where
  rows : Array Listed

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
