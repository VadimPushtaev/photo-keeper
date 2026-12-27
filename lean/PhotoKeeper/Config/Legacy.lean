import PhotoKeeper.Config.Step

namespace PhotoKeeper.Config
open Lean (Json)

structure Deletion where
  source : Bool := false
  raw : Bool := false

def parseDeletion (v : Json) (label : String) : IO Deletion := do
  let some flags := table? v | fail s!"{label} delete must be a table."
  for (key, enabled) in flags do
    if !["source","raw","archive"].contains key || enabled.getBool?.isOk == false then
      fail s!"{label} delete.{key} must be a boolean for source, raw, or archive."
  return ⟨value flags "source" == .bool true, value flags "raw" == .bool true⟩

def legacySteps (src : String) (dest subdir : Layout) (recursive month : Bool)
    (dating : String) (del : Deletion) : List App.Step := Id.run do
  let literal (s : String) : Layout := ⟨[(s.toUTF8, s.toUTF8)], none⟩
  let raw := joinLayout (joinLayout dest (literal "{year}")) subdir
  let copy : App.Step := {kind := "copy", source := .inl src, destination := raw,
                          recursive, date_source := dating, delete_source := del.source}
  if !month then return [copy]
  let output := joinLayout ⟨raw.components.dropLast, none⟩ (literal "{month}")
  let routes := [("video", "video"), ("png", "screenshot"), ("jpeg_without_camera", "pics")]
  let organize : App.Step := {
    kind := "organize"
    source := .inl "previous"
    destination := output
    routes := routes.map (fun (key, dir) => (key, joinLayout output (literal dir)))
    date_source := dating
    delete_source := del.raw
  }
  return [copy, organize]

def parseLegacy (tbl : Table) (name label : String) (enabled : Bool) : IO App.Chain := do
  let src ← (tbl.lookup "source").mapM fun j => remoteSource j (label ++ " source")
  let dest ← (tbl.lookup "destination").mapM fun j => do
    let s ← text j (label ++ " destination")
    let layout ← Host.expandedPath s.toUTF8
    unless Paths.isAbsolute layout do fail s!"{label} destination must be an absolute local path."
    return layout
  if enabled && (src.isNone || dest.isNone) then
    fail s!"{label}: enabled chains require source and destination."
  let subdir ← relativePath (value tbl "subdirectory" (.str "__raw__")) "subdirectory"
  let recursive ← requiredBool (value tbl "recursive" (.bool true)) (label ++ " recursive must be a boolean.")
  let dating ← dateSource (value tbl "date_source" (.str "capture")) label
  let month ← requiredBool (value tbl "sort_by_month" (.bool false)) (label ++ " sort_by_month must be a boolean.")
  if month && (subdir.splitOn "/").getLast? != some "__raw__" then
    fail s!"{label} month sorting requires subdirectory to end in '__raw__'."
  let del ← match tbl.lookup "delete" with | none => pure {} | some j => parseDeletion j label
  if del.source && src.any remoteRoot then
    fail s!"{label} source cleanup requires a named folder, not the remote root."
  let steps ← match src, dest with
    | some s, some d => pure (legacySteps s d (← Host.pathParts subdir.toUTF8) recursive month dating del)
    | _, _ => pure []
  return ⟨name, enabled, steps⟩

end PhotoKeeper.Config
