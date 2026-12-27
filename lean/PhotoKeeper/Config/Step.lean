import PhotoKeeper.App.Types
import PhotoKeeper.Config.Layout

namespace PhotoKeeper.Config
open Lean (Json)

def planStep (step : App.Step) : IO Paths.PlanStep := do
  let source ← match step.source with
    | .inr layout => pure (some layout)
    | .inl "previous" => pure none
    | .inl s => do
      let remote := (s.takeWhile (· != ':')).toString
      let folder := ((s.drop (remote.length + 1)).dropWhile (· == '/')).toString
      pure <| some (← Host.pathParts ((remote ++ ":/" ++ folder).toUTF8))
  return ⟨source, step.outputs, step.delete_source⟩

def parseSource (v : Json) (kind : String) (previous : Bool) (label : String) :
    IO (String ⊕ Layout) := do
  if previous && v == .str "previous" then return .inl "previous"
  match table? v with
  | some [("local", path)] => return .inr (← parseLayout path (label ++ " from.local"))
  | some [("rclone", path)] =>
    if kind == "copy" then return .inl (← remoteSource path (label ++ " from.rclone"))
  | _ => pure ()
  fail s!"{label} needs from.local, from.rclone for copy, or 'previous' after step 1."

def parseRoutes (routes : Table) (dest : Layout) (label : String) : IO (List (String × Layout)) :=
  routes.mapM fun (key, v) => do
    unless ["video", "png", "jpeg_without_camera"].contains key do
      fail s!"{label} has an unknown route {← Host.reprText key}."
    let layout ← parseLayout v (label ++ " routes." ++ key) dest
    let route := if dest.parts.isPrefixOf layout.parts then {layout with base := some dest.root}
      else layout
    return (key, route)

def parseWindow (v : Json) (label : String) : IO (ModifiedWindow Bindings.HostTime) := do
  let some bounds := table? v | fail s!"{label} window requires modified_from and modified_before."
  let some a := bounds.lookup "modified_from" | fail s!"{label} window requires modified_from and modified_before."
  let some b := bounds.lookup "modified_before" | fail s!"{label} window requires modified_from and modified_before."
  unless bounds.length == 2 do fail s!"{label} window requires modified_from and modified_before."
  let read (j : Json) : IO Bindings.HostTime := do
    let .ok t := j.getObjValAs? Bindings.HostTime "timestamp"
      | fail s!"{label} window boundaries must be TOML datetimes with UTC offsets."
    return t
  return ⟨← read a, ← read b⟩

def parseStep (v : Json) (label : String) (previous : Bool) : IO App.Step := do
  let some tbl := table? v | fail s!"{label} must be a table."
  checkKeys tbl ["type","from","to","routes","recursive","date_source","delete_source","window",
    "requests_per_second"] (label ++ " has unknown keys: ")
  let kind := ((value tbl "type").getStr?).toOption.getD ""
  unless ["copy","organize","sort"].contains kind do fail s!"{label} type must be 'copy' or 'organize'."
  let source ← parseSource (value tbl "from") kind previous label
  let dest ← parseLayout (value tbl "to") (label ++ " to")
  let routes ← match tbl.lookup "routes" with
    | none => pure []
    | some j => do
      let some rs := table? j | fail s!"{label} routes must be a table on an organize step."
      if kind == "copy" && !rs.isEmpty then fail s!"{label} routes must be a table on an organize step."
      parseRoutes rs dest label
  let boolError := s!"{label} recursive and delete_source must be booleans."
  let recursive ← requiredBool (value tbl "recursive" (.bool true)) boolError
  let delete ← requiredBool (value tbl "delete_source" (.bool false)) boolError
  let remote := match source with | .inl s => if s == "previous" then none else some s | _ => none
  if delete && remote.any remoteRoot then fail s!"{label} source cleanup requires a named folder, not the remote root."
  let dating ← dateSource (value tbl "date_source" (.str "capture")) label
  let window ← (tbl.lookup "window").mapM fun j => do
    if remote.isNone then fail s!"{label} window requires a copy step with from.rclone."
    parseWindow j label
  let rate ← (tbl.lookup "requests_per_second").mapM fun j => do
    if remote.isNone then fail s!"{label} requests_per_second requires a copy step with from.rclone."
    let bad := s!"{label} requests_per_second must be a positive finite number."
    let .ok spelling := j.getObjValAs? String "number" | fail bad
    let .ok n := Json.parse spelling >>= Json.getNum? | fail bad
    unless validRate n do fail bad
    return spelling
  if let some error := Bindings.windowError window then fail s!"{label} {error}"
  return {
    kind := StepConfig.normalizeKind kind
    source
    destination := dest
    routes
    recursive
    date_source := dating
    delete_source := delete
    window
    requests_per_second := rate
  }

/-- Check each accumulated prefix before considering a later malformed step. -/
def parseSteps (v : Json) (label : String) : IO (List App.Step) := do
  let .arr rows := v | fail s!"{label} steps must be a nonempty array of tables."
  if rows.isEmpty then fail s!"{label} steps must be a nonempty array of tables."
  let mut steps := #[]
  let mut guarded : List Layout := []
  for row in rows do
    let number := steps.size + 1
    let step ← parseStep row s!"{label} step {number}" (!steps.isEmpty)
    let plan ← planStep step
    if (Paths.firstOverlap [plan] guarded number).isSome then
      fail s!"{label} step {number} output overlaps an input or another step's output."
    guarded := plan.outputs ++ (plan.source.filter Paths.isAbsolute).toList ++ guarded
    steps := steps.push step
  return steps.toList

end PhotoKeeper.Config
