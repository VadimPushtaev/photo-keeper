import PhotoKeeper.Config.Host

namespace PhotoKeeper.Config
open Lean (Json)

abbrev Table := List (String × Json)

def table? (v : Json) : Option Table := (v.getObjValAs? Table "items").toOption

def unknownKeys (table : Table) (allowed : List String) : List String :=
  ((table.map Prod.fst).filter (!allowed.contains ·)).mergeSort

/-- All configuration diagnostics use filename-preserving errors. Host failures propagate separately. -/
def isInvalid : IO.Error → Bool
  | .otherError 0x504b _ => true
  | _ => false

def fail {α} (message : String) : IO α := throw (Storage.pathError message.toUTF8)

def checkKeys (table : Table) (allowed : List String) (message : String) : IO Unit := do
  let unknown := unknownKeys table allowed
  unless unknown.isEmpty do fail (message ++ String.intercalate ", " unknown)

def value (table : Table) (key : String) (fallback : Json := .null) : Json :=
  (table.lookup key).getD fallback

def requiredBool (v : Json) (message : String) : IO Bool := do
  let .bool b := v | fail message
  return b

/-- Python's Unicode whitespace set, including its four ASCII record separators. -/
def white (c : Char) : Bool :=
  let n := c.toNat
  (9 ≤ n && n ≤ 13) || (28 ≤ n && n ≤ 32) || (0x2000 ≤ n && n ≤ 0x200A) ||
    [0x85, 0xA0, 0x1680, 0x2028, 0x2029, 0x202F, 0x205F, 0x3000].contains n

def text (v : Json) (label : String) : IO String := do
  let bad := s!"{label} must be a nonempty name or path without surrounding whitespace."
  let .str s := v | fail bad
  if s.isEmpty || white s.front || white s.back then fail bad
  if s.any (· < ' ') then fail s!"{label} must not contain control characters."
  return s

def safeRelative (s : String) : Bool :=
  !s.contains '\\' && !s.contains ':' &&
    (s.splitOn "/").all (fun p => p != "" && p != "." && p != "..")

def relativePath (v : Json) (label : String) : IO String := do
  let s ← text v label
  unless safeRelative s do
    fail s!"{label} must be a relative path without empty, '.' or '..' components."
  return s

def remoteSource (v : Json) (label : String) : IO String := do
  let s ← text v label
  let remote := (s.takeWhile (· != ':')).toString
  let rest := (s.drop remote.length).toString
  let bad := s!"{label} must be a named rclone remote (remote:path)."
  if remote.isEmpty || rest.isEmpty || remote.endsWith " " ||
      [' ', '.', '-'].contains remote.front then fail bad
  let letters := String.ofList (remote.toList.filter (!['_', ' ', '.', '-'].contains ·))
  unless letters.isEmpty || (← Host.isAlnum letters) do fail bad
  let folder := (rest.drop 1).toString
  let stripped := (folder.dropPrefix "/").toString
  unless stripped.isEmpty do
    discard <| relativePath (.str stripped) label
    if (← Host.casefold ((stripped.splitOn "/").head!)) == ".photo-keeper-cleanup" then
      fail s!"{label} is inside the reserved cleanup holding area."
  return s

def remoteRoot (s : String) : Bool :=
  let tail := (s.dropWhile (· != ':')).drop 1
  tail.toString.all (· == '/')

/-- Python accepts rates up to the exact integer represented by the largest finite binary64. -/
def maxRateInteger : Nat := (2^53 - 1) * 2^971

/-- TOML numeric spelling retains a decimal mantissa and its scale, including huge integers. -/
def validRate (n : Lean.JsonNumber) : Bool :=
  0 < n.mantissa && n.mantissa.natAbs ≤ maxRateInteger * 10^n.exponent

def dateSource (v : Json) (label : String) : IO String := do
  match v with
  | .str s => if ["capture", "modified"].contains s then return s
  | _ => pure ()
  fail s!"{label} date_source must be 'capture' or 'modified'."

end PhotoKeeper.Config
