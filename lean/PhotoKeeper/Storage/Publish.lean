import PhotoKeeper.Storage.Digest
import PhotoKeeper.Remote.Presence

namespace PhotoKeeper.Storage
open LeanPy.Python

abbrev ReadDigest := ByteArray → String → IO String

/-- Use the running Python release's pathlib suffix rules for existing archive names. -/
def suffixOf (n : ByteArray) : IO ByteArray := do
  let path ← call "pathlib" "PurePosixPath" #[← pyPath n]
  fromPath (← path.getAttr "suffix")

/-- Truncate a UTF-8 name at a scalar boundary (filesystem surrogate escapes occupy three bytes). -/
def truncateName (n : ByteArray) (limit : Nat) : ByteArray := Id.run do
  if n.size ≤ limit then return n
  let mut endAt := limit
  for _ in [:3] do
    if endAt > 0 && n[endAt]! &&& 0xc0 == 0x80 then endAt := endAt - 1
  return n.extract 0 endAt

def alternate (p : ByteArray) (digest : String) : IO ByteArray := do
  let n := name p
  -- The deployed publisher computes its filename budget with strict UTF-8.
  if (String.fromUTF8? n).isNone then
    discard <| (← pyPath n).callMethod "encode" #[]
  let suffix ← suffixOf n
  let stem := n.extract 0 (n.size - suffix.size)
  let ending := ("--" ++ digest).toUTF8 ++ suffix
  if stem.size + ending.size ≤ 255 then return join (parent p) (stem ++ ending)
  let tag := (← sha256 n).take 12
  let ending := s!"--{tag}--{digest}".toUTF8 ++ truncateName suffix 32
  return join (parent p) (truncateName stem (255 - ending.size) ++ ending)

inductive Choice where | original | alternate | conflict deriving DecidableEq, Repr

def vacant (originalExists alternateExists : Bool) : Choice :=
  if !originalExists then .original else if !alternateExists then .alternate else .conflict

def choose (getDigest : ReadDigest) (root preferred : ByteArray) (expected : Int)
    (sum : Remote.Checksum) : IO (ByteArray × Bool) := do
  let alt ← alternate preferred sum.2
  checkPath root preferred
  let originalSize ← size preferred
  if originalSize == some expected then
    if (← getDigest preferred sum.1) == sum.2 then return (preferred, true)
  checkPath root alt
  let altSize ← size alt
  if altSize == some expected then
    if (← getDigest alt sum.1) == sum.2 then return (alt, true)
  match vacant originalSize.isSome altSize.isSome with
  | .original => return (preferred, false)
  | .alternate => return (alt, false)
  | .conflict => throw (pathError ("Conflicting content already exists at ".toUTF8 ++ alt))

def publish (getDigest : ReadDigest) (root preferred staged : ByteArray) (expected : Int)
    (sum : Remote.Checksum) : IO (ByteArray × Bool) := do
  for _ in [:3] do
    let (target, unchanged) ← choose getDigest root preferred expected sum
    if unchanged then return (target, true)
    try
      discard <| call "os" "link" #[← pyPath staged, ← pyPath target]
      return (target, false)
    catch e => if !exceptionIs e "FileExistsError" then throw e
  throw (pathError ("Destination kept changing while publishing: ".toUTF8 ++ preferred))

def contentMatches (root p : ByteArray) (expected : Int) (sum : String) : IO Bool := do
  checkPath root p
  if (← size p) != some expected then return false
  return (← localDigest p "sha256") == sum

end PhotoKeeper.Storage
