import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Remote.RcloneListing

/-- Only string-valued hash fields can carry an rclone digest. -/
def algorithms : List (String × Nat) :=
  [("sha256", 64), ("dropbox", 64), ("sha1", 40), ("md5", 32), ("quickxor", 40), ("mailru", 40)]

def validDigest (length : Nat) (text : String) : Bool :=
  text.length == length && text.toList.all fun c =>
    ('0' ≤ c && c ≤ '9') || ('A' ≤ c && c ≤ 'F') || ('a' ≤ c && c ≤ 'f')

def checksum (hashes : List Checksum) : Option Checksum :=
  algorithms.findSome? fun (kind, len) => do
    let digest ← hashes.lookup kind
    guard (validDigest len digest)
    return (kind, digest.toLower)

/-- Validate the literal components before a host Path can collapse a dot or empty component. -/
def safeName (path : ByteArray) : Bool :=
  (path.data.toList.splitOn 47).all fun p =>
    !p.isEmpty && p != [46] && p != [46, 46] &&
      p.all fun c => c ≥ 32 && c != 92 && c != 58

structure Candidate where
  label : String
  path : Option (Array Nat)
  folded : String
  firstFold : Array Nat
  size : Option Int
  timeValid : Bool
  modified : Option Stamp
  hashes : Option (List (String × String))
  deriving Lean.FromJson

def parse (raw : Candidate) : Except String Listed := do
  let some bytes := raw.path | throw s!"rclone returned an unsafe file path: {raw.label}"
  let path : ByteArray := ⟨bytes.map Nat.toUInt8⟩
  unless safeName path do throw s!"rclone returned an unsafe file path: {raw.label}"
  let some size := raw.size.filter (· ≥ -1) | throw s!"rclone returned an invalid size for {raw.label}."
  unless raw.timeValid do throw s!"rclone returned an invalid modification date for {raw.label}."
  let some hashes := raw.hashes | throw s!"rclone returned invalid hashes for {raw.label}."
  return ⟨⟨path, size, raw.modified.filter (·.year != 1), checksum hashes⟩, raw.folded⟩

def read (chunks : List String) (atRoot : Bool) : Except ByteArray Listing := do
  let parsed ← (decodeChunks chunks fun (row : Option Candidate) => do
    let some r := row | throw "rclone returned an invalid file listing."
    let entry ← parse r
    let first : ByteArray := ⟨r.firstFold.map Nat.toUInt8⟩
    return (entry, first == ".photo-keeper-cleanup".toUTF8)).mapError String.toUTF8
  let mut seen : Std.HashSet ByteArray := {}
  let mut files := #[]
  for (r, reserved) in parsed do
    if seen.contains r.path then
      throw ("rclone listed multiple files at ".toUTF8 ++ r.path ++ ". Resolve the duplicate.".toUTF8)
    seen := seen.insert r.path
    unless atRoot && reserved do files := files.push r
  return ⟨files⟩

end PhotoKeeper.Remote.RcloneListing
