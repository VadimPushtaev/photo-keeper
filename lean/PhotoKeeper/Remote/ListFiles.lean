import PhotoKeeper.Remote.Transport
import PhotoKeeper.Remote.ListingStream
import PhotoKeeper.Remote.Timestamp
import PhotoKeeper.App.Console

namespace PhotoKeeper.Remote
open LeanPy.Python (Py)

private def get (row : Py) (key : String) : IO Py := do row.callMethod "get" #[← Py.ofString key]

private def readHashes (dict : Py) : IO (List Checksum) := do
  let mut sums := []
  for (kind, _) in RcloneListing.algorithms do
    let value ← get dict kind
    if (← value.typeName) == "str" then
      -- A C string conversion truncates NUL. Validate the original code points.
      let b ← Storage.fromPath value
      if let some text := String.fromUTF8? b then sums := (kind, text) :: sums
  return sums

private def record (raw : Py) : IO (Listed × Bool) := do
  unless (← raw.typeName) == "dict" do throw <| IO.userError "rclone returned an invalid file listing."
  let path ← get raw "Path"
  let label ← path.repr
  unless (← path.typeName) == "str" do throw <| IO.userError s!"rclone returned an unsafe file path: {label}"
  let name ← Storage.fromPath path
  unless RcloneListing.safeName name do throw <| IO.userError s!"rclone returned an unsafe file path: {label}"
  let size ← get raw "Size"
  let size ← if (← size.typeName) == "int" then pure (← size.str).toInt? else pure none
  let some size := size.filter (· ≥ -1) | throw <| IO.userError s!"rclone returned an invalid size for {label}."
  let time ← get raw "ModTime"
  let mut modified := none
  if ← time.toBool then
    unless (← time.typeName) == "str" do throw <| IO.userError s!"rclone returned an invalid modification date for {label}."
    let dt ← try isoDatetime time catch e =>
      if Storage.exceptionIs e "ValueError" then throw <| IO.userError s!"rclone returned an invalid modification date for {label}."
      throw e
    let s ← stamp dt
    if s.year != 1 then modified := some s
  let hashes ← get raw "Hashes"
  let mut sum := none
  if ← hashes.toBool then
    unless (← hashes.typeName) == "dict" do throw <| IO.userError s!"rclone returned invalid hashes for {label}."
    sum := RcloneListing.checksum (← readHashes hashes)
  let folded ← path.callMethod "casefold" #[]
  let reserved ← (← (← folded.callMethod "partition" #[← Py.ofString "/"]).getItem (← Py.ofInt 0)).eq
    (← Py.ofString ".photo-keeper-cleanup")
  return (⟨⟨name, size, modified, sum⟩, ← Storage.hexPath folded⟩, reserved)

def listFiles (client : App.Client) (source : String) (recursive : Bool) : IO Listing := do
  let bytes ← Transport.listing client source recursive
  let rows ← IO.mkRef (#[] : Array Listed)
  let seen ← IO.mkRef ({} : Std.HashSet ByteArray)
  let invalid ← IO.mkRef (none : Option IO.Error)
  let duplicate ← IO.mkRef (none : Option ByteArray)
  let atRoot := Transport.atRoot source
  visitListingRows bytes fun item => do
    if (← invalid.get).isSome then return
    let (entry, reserved) ← try record item catch err =>
      if App.interrupted err then throw err
      invalid.set (some err)
      return
    let existed ← seen.modifyGet fun s => (s.contains entry.path, s.insert entry.path)
    if existed && (← duplicate.get).isNone then duplicate.set (some entry.path)
    unless atRoot && reserved do rows.modify (·.push entry)
  if let some err ← invalid.get then throw err
  if let some path ← duplicate.get then
    throw <| IO.userError s!"rclone listed multiple files at {Storage.pathText path}. Resolve the duplicate."
  return ⟨← rows.get⟩

end PhotoKeeper.Remote
