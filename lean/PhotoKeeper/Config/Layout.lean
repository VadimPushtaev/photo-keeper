import PhotoKeeper.Config.Values
import PhotoKeeper.Paths.Plan

namespace PhotoKeeper.Config

def placeholderOK (p : ByteArray) : Bool :=
  !(p.data.contains 123 || p.data.contains 125) || Layout.Template.fieldNames.contains p

def validParts (parts : List ByteArray) : Bool :=
  !parts.contains "..".toUTF8 && parts.all placeholderOK &&
    Layout.Template.fieldNames.all (fun field => parts.countP (· == field) ≤ 1)

def joinLayout (parent child : Layout) : Layout :=
  ⟨parent.components ++ child.components, none⟩

def parseLayout (v : Lean.Json) (label : String) (parent : Option Layout := none) : IO Layout := do
  let s ← text v label
  let raw ← try Host.expandedPath s.toUTF8 catch e =>
    if Storage.exceptionIs e "RuntimeError" || Storage.exceptionIs e "UnicodeEncodeError" then
      fail s!"{label} cannot resolve the home directory in {← Host.reprText s}."
    else throw e
  let mut layout := raw
  let mut forbidden := s.contains '\\' || s.contains ':'
  if let some base := parent then
    unless Paths.isAbsolute raw do
      let relative ← relativePath v "route"
      layout := joinLayout base (← Host.pathParts relative.toUTF8)
      let joined := Layout.joinParts layout.parts
      if joined.data.any (· < 32) then fail s!"{label} must not contain control characters."
      forbidden := joined.data.contains 92 || joined.data.contains 58
  if !Paths.isAbsolute layout || layout.parts == ["/".toUTF8] || forbidden then
    fail s!"{label} must be an absolute local folder."
  unless validParts layout.parts do
    fail s!"{label} uses an invalid folder or date placeholder."
  return layout

end PhotoKeeper.Config
