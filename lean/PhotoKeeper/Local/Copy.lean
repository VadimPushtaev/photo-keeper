import PhotoKeeper.Local.Scan
import PhotoKeeper.Local.Route
import PhotoKeeper.App.Console

namespace PhotoKeeper.Local
open LeanPy.Python

structure Copy where
  raw : ByteArray
  relative : ByteArray
  archive : ByteArray
  size : Int
  digest : String
  rawRoot : ByteArray
  archiveRoot : ByteArray

private def fileDate (stat : Py) : IO (Int × Int) := do
  let mod ← import_ "datetime"
  let stamp ← (← mod.getAttr "datetime").callMethod "fromtimestamp"
    #[← stat.getAttr "st_mtime", ← mod.getAttr "UTC"]
  return (← (← stamp.getAttr "year").toInt, ← (← stamp.getAttr "month").toInt)

private def destination (step : App.Step) (f : File) (stat : Py) : IO (ByteArray × ByteArray) := do
  let suffix ← Storage.pyPath (← Storage.suffixOf (Storage.name f.raw))
  let extension := Storage.pathText (← Storage.fromPath (← suffix.callMethod "lower" #[]))
  let needDate := inspectDate step
  let info ← if inspectCamera extension step.routes || needDate then Media.read f.raw else pure {}
  let (year, month) ← if needDate then info.capture.elim (fileDate stat) pure else fileDate stat
  let layout := selectOutput step extension info.hasCamera
  let path := Layout.joinParts (f.folder.renderDestination layout year month)
  return (Layout.joinParts layout.root, Storage.join path f.relative)

private def stage (copy : Copy) (mtime : Int) : IO (ByteArray × Bool) := do
  let dir := Storage.parent copy.archive
  Storage.mkdirParents dir
  Storage.checkPath copy.archiveRoot copy.archive
  let tmp ← Storage.callKw "tempfile" "NamedTemporaryFile" #[]
    #[("prefix", ← Py.ofString ".photo-keeper-"), ("dir", ← Storage.pyPath dir)]
  try
    let file ← Storage.call "builtins" "open" #[← Storage.pyPath copy.raw, ← Py.ofString "rb"]
    try discard <| Storage.callKw "shutil" "copyfileobj" #[file, tmp] #[("length", ← Py.ofInt 1048576)]
    finally discard <| file.callMethod "close" #[]
    discard <| tmp.callMethod "flush" #[]
    let staged ← Storage.fromPath (← tmp.getAttr "name")
    unless ← Storage.contentMatches copy.archiveRoot staged copy.size copy.digest do
      throw (IO.userError "Local input changed or the output failed verification.")
    Storage.setMtimeNs staged mtime
    discard <| Storage.call "os" "fsync" #[← tmp.callMethod "fileno" #[]]
    Storage.publish Storage.localDigest copy.archiveRoot copy.archive staged copy.size ("sha256", copy.digest)
  finally discard <| tmp.callMethod "close" #[]

inductive Outcome where | planned | unchanged | copied

def account (counts : App.Counts) (organize : Bool) : Outcome → App.Counts
  | .planned => if organize then {counts with sortPlanned := counts.sortPlanned+1}
                else {counts with planned := counts.planned+1}
  | .unchanged => if organize then {counts with sortUnchanged := counts.sortUnchanged+1}
                  else {counts with unchanged := counts.unchanged+1}
  | .copied => if organize then {counts with sorted := counts.sorted+1}
               else {counts with copied := counts.copied+1}

private def prepare (step : App.Step) (f : File) (dry : Bool) : IO (Outcome × Option Copy) := do
  Storage.checkPath f.root f.raw
  let stat ← Storage.call "os" "stat" #[← Storage.pyPath f.raw]
  let (root, preferred) ← destination step f stat
  let size ← (← stat.getAttr "st_size").toInt
  let digest ← Storage.localDigest f.raw "sha256"
  let (target, unchanged) ← Storage.choose Storage.localDigest root preferred size ("sha256", digest)
  let copy : Copy := ⟨f.raw, f.relative, preferred, size, digest, f.root, root⟩
  if unchanged then return (.unchanged, some {copy with archive := target})
  if dry then
    App.infoBytes (s!"Would {step.kind} ".toUTF8 ++ f.raw ++ " to ".toUTF8 ++ target)
    return (.planned, none)
  let ns ← (← stat.getAttr "st_mtime_ns").str
  let some mtime := ns.toInt? | throw (IO.userError "Invalid file mtime")
  let (published, same) ← stage copy mtime
  if !same then
    let verb := if step.kind == "organize" then "Organized " else "Copied "
    App.infoBytes (verb.toUTF8 ++ f.raw ++ " to ".toUTF8 ++ published)
  return (if same then .unchanged else .copied, some {copy with archive := published})

def copy (_client : App.Client) (step : App.Step) (sources : List Layout) (dry : Bool) :
    IO (App.Counts × Array Copy) :=
  scan sources step.recursive ({}, #[]) fun (counts, copies) file => do
    try
      let (outcome, evidence) ← prepare step file dry
      return (account counts (step.kind == "organize") outcome, evidence.elim copies copies.push)
    catch e =>
      if App.interrupted e || Storage.exceptionIs e "UnicodeEncodeError" then throw e
      App.errorBytes (s!"Cannot {step.kind} ".toUTF8 ++ file.raw ++ ": ".toUTF8 ++ Storage.errorBytes e)
      return ({counts with failed := counts.failed+1}, copies)

end PhotoKeeper.Local
