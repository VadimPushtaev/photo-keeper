namespace PhotoKeeper.Layout

/-- Path components use UTF-8 bytes, preserving Python surrogate escapes. Date syntax is ASCII. -/
abbrev Name := ByteArray
scoped instance : Coe String Name := ⟨String.toUTF8⟩

namespace Template

def fieldNames : List Name := ["{year}", "{month}"]

def fields (parts : List Name) : List Name :=
  fieldNames.filter parts.contains

def root (parts parent : List Name) (base : Option (List Name)) : List Name :=
  base.getD (if parts.any fieldNames.contains then parts.takeWhile (!fieldNames.contains ·)
             else parent)

def padDecimal (width : Nat) (value : Int) : String :=
  let sign := if value < 0 then "-" else ""
  let digits := toString value.natAbs
  sign ++ String.ofList (List.replicate (width - sign.length - digits.length) '0') ++ digits

def render (parts : List Name) (year month : Int) : List Name :=
  parts.map fun part =>
    if part == "{year}".toUTF8 then (padDecimal 4 year).toUTF8
    else if part == "{month}".toUTF8 then (padDecimal 2 month).toUTF8
    else part

def dateWidth (field : Name) : Nat := if field == "{year}" then 4 else 2

/-- A cheap directory scan filter. Calendar validation still happens in `datePart`. -/
def entryPattern (field : Name) : String := "[0-9]{" ++ toString (dateWidth field) ++ "}"

def datePart (field name : Name) : Option Nat := do
  if name.size != dateWidth field || !name.data.all (fun c => 48 ≤ c && c ≤ 57) then none
  else if field == "{year}" then (← String.fromUTF8? name).toNat?
  else if field == "{month}" then
    let value ← (← String.fromUTF8? name).toNat?
    if 1 ≤ value && value ≤ 12 then some value else none
  else none

end Template
end PhotoKeeper.Layout
