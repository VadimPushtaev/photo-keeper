import Lean.Data.Json
import LeanPy.Python
import PhotoKeeper.Layout

namespace PhotoKeeper.Storage
open LeanPy.Python

/-- Call a host primitive with positional arguments. Filename arguments are never interpolated. -/
def call (mod attr : String) (args : Array Py) : IO Py := do
  (← (← import_ mod).getAttr attr).call args

def callKw (mod attr : String) (args : Array Py) (kw : Array (String × Py)) : IO Py := do
  (← (← import_ mod).getAttr attr).callKw args kw

/-- Byte paths use the same lossless surrogatepass convention as the existing Lean filesystem API. -/
def pyPath (path : ByteArray) : IO Py := do
  (← Py.ofBytes path).callMethod "decode" #[← Py.ofString "utf-8", ← Py.ofString "surrogatepass"]

private def digit (c : UInt8) : UInt8 := if c < 58 then c - 48 else c - 87

def fromHex (hex : String) : ByteArray := Id.run do
  let bytes := hex.toUTF8
  let mut result := ByteArray.emptyWithCapacity (bytes.size / 2)
  for i in [:bytes.size / 2] do
    result := result.push (16 * digit bytes[2*i]! + digit bytes[2*i+1]!)
  return result

def hexPath (s : Py) : IO String := do
  let bytes ← s.callMethod "encode" #[← Py.ofString "utf-8", ← Py.ofString "surrogatepass"]
  (← bytes.callMethod "hex" #[]).toString'

def fromPath (s : Py) : IO ByteArray := do return fromHex (← hexPath s)

def folded (path : ByteArray) : IO String := do hexPath (← (← pyPath path).callMethod "casefold" #[])

def argInt (n : Int) : IO Py := do call "builtins" "int" #[← Py.ofString (toString n)]

def sequence (p : Py) : IO (Array Py) := do
  (Array.range (← p.length).toNat).mapM fun (i : Nat) => do p.getItem (← Py.ofInt i)

/-- Only recover the specific Python exception emitted by the requested syscall. -/
def exceptionIs (e : IO.Error) (name : String) : Bool :=
  if let .userError s := e then s.startsWith (name ++ ":") else false

/-- Domain diagnostics keep literal filenames until the logger converts them to Python text. -/
def pathError (message : ByteArray) : IO.Error :=
  .otherError 0x504b (Lean.toJson (message.data.map UInt8.toNat)).compress

def errorBytes (e : IO.Error) : ByteArray := Id.run do
  if let .otherError 0x504b raw := e then
    if let .ok (octets : Array Nat) := Lean.Json.parse raw >>= Lean.fromJson? then
      return ⟨octets.map Nat.toUInt8⟩
  return (toString e).toUTF8

def pathText (p : ByteArray) : String := String.fromUTF8? p |>.getD "<non-UTF-8 path>"

def parts (p : ByteArray) : List ByteArray := Id.run do
  let raw := p.data.toList.splitOn 47
  let names := (raw.filter fun x => !x.isEmpty && x != [46]).map fun x => ByteArray.mk x.toArray
  if p[0]? != some 47 then return names
  let anchor := if p[1]? == some 47 && p[2]? != some 47 then "//" else "/"
  return anchor.toUTF8 :: names

def parent (p : ByteArray) : ByteArray :=
  let names := parts p
  if names.length == 1 && names.head?.any Layout.isAnchor then p else Layout.joinParts names.dropLast

def name (p : ByteArray) : ByteArray := (parts p).getLast?.getD .empty

def join (p q : ByteArray) : ByteArray := if p == ".".toUTF8 then q else Layout.joinPart p q

def isDir (p : ByteArray) : IO Bool := do (← call "os.path" "isdir" #[← pyPath p]).toBool

def isLink (p : ByteArray) : IO Bool := do (← call "os.path" "islink" #[← pyPath p]).toBool

def checkPath (root path : ByteArray) : IO Unit := do
  let some relative := Layout.relativeParts (parts path) (parts root)
    | throw (IO.userError "Destination path escapes the configured root.")
  let mut current := root
  for component in relative do
    if component == "..".toUTF8 then throw (IO.userError "Destination path escapes the configured root.")
    current := join current component
    if ← isLink current then throw (pathError ("Refusing destination symlink: ".toUTF8 ++ current))

def size (p : ByteArray) (skipNonRegular := false) : IO (Option Int) := do
  let info ← try call "os" "lstat" #[← pyPath p] catch e =>
    if exceptionIs e "FileNotFoundError" then return none else throw e
  if !(← (← call "stat" "S_ISREG" #[← info.getAttr "st_mode"]).toBool) then
    if skipNonRegular then return none
    throw (pathError ("Destination is not a regular file: ".toUTF8 ++ p))
  return some (← (← info.getAttr "st_size").toInt)

def mkdirParents (p : ByteArray) : IO Unit := do
  discard <| callKw "os" "makedirs" #[← pyPath p] #[("exist_ok", ← Py.ofBool true)]

def sync (p : ByteArray) : IO Unit := do
  let file ← call "builtins" "open" #[← pyPath p, ← Py.ofString "rb"]
  try discard <| call "os" "fsync" #[← file.callMethod "fileno" #[]]
  finally discard <| file.callMethod "close" #[]

def setMtimeNs (p : ByteArray) (ns : Int) : IO Unit := do
  let t ← argInt ns
  discard <| callKw "os" "utime" #[← pyPath p] #[("ns", ← Py.ofTuple #[t, t])]

def removeFile (p : ByteArray) : IO Unit := do discard <| call "os" "unlink" #[← pyPath p]

end PhotoKeeper.Storage
