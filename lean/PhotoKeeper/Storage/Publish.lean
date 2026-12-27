import PhotoKeeper.Storage.Digest
import PhotoKeeper.Remote.Presence

namespace PhotoKeeper.Storage
open LeanPy.Python

abbrev ReadDigest := ByteArray → String → IO String

/-- Split the last suffix using the POSIX pathlib spelling, including dotfile handling. -/
def splitName (n : ByteArray) : ByteArray × ByteArray := Id.run do
  let mut last := 0
  for i in [:n.size] do
    if n[i]! == 46 then last := i
  if last == 0 || last + 1 == n.size then return (n, .empty)
  return (n.extract 0 last, n.extract last n.size)

/-- Truncate a UTF-8 name at a scalar boundary (filesystem surrogate escapes occupy three bytes). -/
def truncateName (n : ByteArray) (limit : Nat) : ByteArray := Id.run do
  if n.size ≤ limit then return n
  let mut endAt := limit
  for _ in [:3] do
    if endAt > 0 && n[endAt]! &&& 0xc0 == 0x80 then endAt := endAt - 1
  return n.extract 0 endAt

def alternate (p : ByteArray) (digest : String) : IO ByteArray := do
  let n := name p
  let (stem, suffix) := splitName n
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
  | .conflict => throw (IO.userError s!"Conflicting content already exists at {pathText alt}")

def publish (getDigest : ReadDigest) (root preferred staged : ByteArray) (expected : Int)
    (sum : Remote.Checksum) : IO (ByteArray × Bool) := do
  for _ in [:3] do
    let (target, unchanged) ← choose getDigest root preferred expected sum
    if unchanged then return (target, true)
    try
      discard <| call "os" "link" #[← pyPath staged, ← pyPath target]
      return (target, false)
    catch e => if !exceptionIs e "FileExistsError" then throw e
  throw (IO.userError s!"Destination kept changing while publishing: {pathText preferred}")

def contentMatches (root p : ByteArray) (expected : Int) (sum : String) : IO Bool := do
  checkPath root p
  if (← size p) != some expected then return false
  return (← localDigest p "sha256") == sum

end PhotoKeeper.Storage
