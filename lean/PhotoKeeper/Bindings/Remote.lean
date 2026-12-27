import LeanPy.Python
import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Bindings
open LeanPy Remote

@[python "remote_listing"] def remoteListing (rows : String) : IO Listing := do
  Runtime.markMultiThreaded (← IO.ofExcept (Listing.read rows))

@[python "upstream_index"] def upstreamIndex (snapshots : List Listing) : IO Presence :=
  Runtime.markMultiThreaded (Listing.presence snapshots)

@[python "upstream_match"] def upstreamMatch (p : Presence) (folded size : String)
    (known : List (String × String)) : Bool × Option String :=
  match p.check folded size.toInt! known with
  | .present => (true, none)
  | .absent => (false, none)
  | .hash kind => (false, some kind)

end PhotoKeeper.Bindings
