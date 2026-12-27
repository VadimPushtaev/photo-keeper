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

def checkName (path : ByteArray) (label : String) : Except String ByteArray :=
  if safeName path then .ok path else .error s!"rclone returned an unsafe file path: {label}"

end PhotoKeeper.Remote.RcloneListing
