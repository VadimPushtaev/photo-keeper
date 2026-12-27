import PhotoKeeper.Layout
import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Remote

inductive Dating where
  | fixed | modified | captureYear | captureMonth
  deriving DecidableEq, Repr

def dating (layout : Layout) (capture : Bool) : Dating :=
  if layout.fields.isEmpty then .fixed
  else if !capture then .modified
  else if layout.fields.contains "{month}".toUTF8 then .captureMonth else .captureYear

def destination (layout : Layout) (mode : Dating) (entry : Listed)
    (capture : Option (Int × Int)) : Option ByteArray := do
  let parts ← match mode with
    | .fixed => some layout.parts
    | _ => do
      let (year, month) ← capture.orElse fun _ => entry.modified.map fun s => (s.year, s.month)
      pure (layout.render year month)
  return Layout.joinPart (Layout.joinParts parts) entry.path

inductive Lookup where
  | skip | preferred | search
  deriving DecidableEq, Repr

def lookup (entry : Listed) (mode : Dating) : Lookup :=
  if entry.checksum.isNone || entry.size < 0 then .skip
  else match mode with
    | .fixed | .modified => .preferred
    | _ => .search

/-- Decide which digest verifies staged data. A failed transfer cannot supply its own evidence. -/
def verifySize (entry : Listed) (failedBatch : Bool) (actual : Option Int) : Except String String := do
  if failedBatch && entry.checksum.isNone then
    throw "Cannot verify this file after a failed batch without a remote checksum."
  let some size := actual | throw "rclone did not download the listed file."
  if entry.size ≥ 0 && entry.size != size then throw "Download failed size verification."
  return (entry.checksum.map Prod.fst).getD "sha256"

def verifyDigest (listed : Option Checksum) (actual : String) : Except String Checksum :=
  match listed with
  | none => .ok ("sha256", actual)
  | some (kind, expected) =>
    if expected == actual then .ok (kind, expected) else .error "Download failed checksum verification."

end PhotoKeeper.Remote
