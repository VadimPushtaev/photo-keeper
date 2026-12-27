import PhotoKeeper.Remote.RcloneListing
import PhotoKeeper.Bindings.Remote.Cleanup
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

@[python "layout_remote_plan"] def remote_plan (layout : Layout) (capture : Bool) (batch_size : Nat)
    (bounds : Option ((Int × Nat × Option Int) × (Int × Nat × Option Int))) : IO Plan := do
  if batch_size == 0 then throw (IO.userError "Batch size must be positive")
  Runtime.markMultiThreaded ⟨layout, dating layout capture, bounds.map (fun (lo, hi) => ⟨lo, hi⟩), batch_size⟩

@[python "remote_copy"] def remoteCopy (plan : Plan) (l : Listing) (dry : Bool) : IO Python.Py :=
  RemoteIO.callable fun e => RemoteIO.copy e plan l dry

@[python "remote_cleanup"] def remoteCleanup (plan : Plan) (l : Listing) (p : Presence) (dry : Bool) : IO Python.Py :=
  RemoteIO.callable fun e => RemoteIO.cleanup e plan l p dry

@[python "rclone_listing"] def rcloneListing (rows : String) (atRoot : Bool) :
    IO (Option Listing × Option Python.Py) := do
  let candidates ← IO.ofExcept (Lean.Json.parse rows >>= Lean.fromJson?)
  match RcloneListing.read candidates atRoot with
  | .ok l => return (some (← Runtime.markMultiThreaded l), none)
  | .error msg => Python.init (); return (none, some (← Python.Py.ofBytes msg))

@[python "provider_digest"] def providerDigest (wire : String) : Option String := do
  let (kind, digest) : String × String ← (Lean.Json.parse wire >>= Lean.fromJson?).toOption
  let length ← RcloneListing.algorithms.lookup kind
  guard (RcloneListing.validDigest length digest)
  return digest.toLower

end PhotoKeeper.Bindings
