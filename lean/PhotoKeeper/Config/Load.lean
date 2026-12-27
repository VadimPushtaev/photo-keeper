import PhotoKeeper.Config.Legacy

namespace PhotoKeeper.Config
open Lean (Json)
open LeanPy.Python (Py)

def parseRclone (v : Json) (configPath : ByteArray) : IO (Option ByteArray) := do
  let some settings := table? v | fail "'rclone' must be a table."
  checkKeys settings ["config_file"] "Unknown rclone keys: "
  let some file := settings.lookup "config_file" | return none
  let s ← text file "config_file"
  let path ← Host.expandedPath s.toUTF8
  if Paths.isAbsolute path then return some (Layout.joinParts path.parts)
  let parent ← Host.configDirectory configPath
  return some (Layout.joinParts (Storage.parts parent ++ path.parts))

def parseChain (v : Json) (label : String) (names : Std.HashSet String) : IO App.Chain := do
  let some tbl := table? v | fail s!"{label} must be a table."
  checkKeys tbl ["name","enabled","source","destination","subdirectory","recursive","date_source",
    "sort_by_month","delete","steps"] (label ++ " has unknown keys: ")
  let name ← text (value tbl "name") (label ++ " name")
  if names.contains name then fail s!"Duplicate chain name: {← Host.reprText name}."
  let enabled ← requiredBool (value tbl "enabled" (.bool false)) s!"{label} 'enabled' must be a boolean."
  if let some steps := tbl.lookup "steps" then
    unless (unknownKeys tbl ["name","enabled","steps"]).isEmpty do
      fail s!"{label} cannot mix explicit steps with legacy settings."
    return ⟨name, enabled, ← parseSteps steps label⟩
  parseLegacy tbl name label enabled

def parseInventory (v : Json) (path : ByteArray) : IO App.Inventory := do
  let some tbl := table? v | fail "Internal error decoding TOML table."
  if (tbl.lookup "dropbox").isSome then
    fail "Replace [dropbox] with rclone configuration. See the README."
  checkKeys tbl ["chains","rclone"] "Unknown configuration keys: "
  let rclone ← match tbl.lookup "rclone" with | none => pure none | some j => parseRclone j path
  let .arr rows := value tbl "chains" (.arr #[]) | fail "'chains' must be an array of tables ([[chains]])."
  let mut chains := #[]
  let mut names : Std.HashSet String := {}
  for row in rows do
    let chain ← parseChain row s!"Chain #{chains.size + 1}" names
    names := names.insert chain.name
    chains := chains.push chain
  return ⟨chains.toList, rclone⟩

/-- Python supplies ordered, typed TOML syntax and any original parser diagnostic. -/
def load (path : ByteArray) : IO App.Inventory := do
  LeanPy.Python.init ()
  let response ← Storage.call "photo_keeper._config_host" "read_document" #[← Py.ofBytes path]
  let doc ← IO.ofExcept (Json.parse (← response.toString'))
  if let .str message := doc then
    throw (Storage.pathError ("Cannot load ".toUTF8 ++ path ++ ": ".toUTF8 ++ message.toUTF8))
  parseInventory doc path

end PhotoKeeper.Config
