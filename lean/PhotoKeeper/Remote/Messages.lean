import PhotoKeeper.Remote.Plan
import PhotoKeeper.App.Console
import PhotoKeeper.Storage.Host

namespace PhotoKeeper.Remote

/-- Format the nearest tenth, using even ties as with the previous Python format string. -/
def formatSize (size : Int) : String := Id.run do
  if size < 0 then return "unknown size"
  let n := size.toNat
  if n < 1024 then return s!"{n} B"
  let mut scale := 1024
  let mut unit := "EiB"
  for label in ["KiB", "MiB", "GiB", "TiB", "PiB"] do
    if n < scale * 1024 then
      unit := label
      break
    scale := scale * 1024
  let q := (n * 10) / scale
  let twice := 2 * ((n * 10) % scale)
  let rounded := if twice > scale || (twice == scale && q % 2 == 1) then q + 1 else q
  return s!"{rounded/10}.{rounded%10} {unit}"

def batchMessage (rows : Array Listed) (slot count : Nat) : ByteArray := Id.run do
  let mut largest : Option Listed := none
  let mut total := 0
  let mut missing := 0
  for r in rows do
    if r.size < 0 then missing := missing + 1 else
      total := total + r.size
      if largest.all (fun l => l.size < r.size) then largest := some r
  let unit := if rows.size == 1 then "file" else "files"
  let label := s!"Downloading batch {slot}/{count} ({rows.size} {unit}, "
  let some r := largest | return (label ++ "size unknown).").toUTF8
  let unknown := if missing == 0 then "" else s!" listed, {missing} with unknown size"
  return (label ++ formatSize total ++ unknown ++ "). Largest listed file is ").toUTF8 ++
    r.path ++ s!" ({formatSize r.size}).".toUTF8

/-- Reconstruct the fixed-offset ISO window labels from the comparison key. -/
private def wallText (t : Bindings.HostTime) : IO String := do
  let dt ← (← LeanPy.Python.import_ "datetime").getAttr "datetime"
  let day := t.1 / 86400000000
  let clock := t.1 % 86400000000
  let midnight ← dt.callMethod "fromordinal" #[← Storage.argInt day]
  let dayTime ← Storage.callKw "datetime" "timedelta" #[] #[("microseconds", ← Storage.argInt clock)]
  let wall ← midnight.add dayTime
  let some offset := t.2.2 | (← wall.callMethod "isoformat" #[]).toString'
  let displacement ← Storage.callKw "datetime" "timedelta" #[] #[("microseconds", ← Storage.argInt offset)]
  let zone ← Storage.call "datetime" "timezone" #[displacement]
  let zoned ← (← wall.getAttr "replace").callKw #[] #[("tzinfo", zone)]
  (← zoned.callMethod "isoformat" #[]).toString'

def selectedRows (plan : Plan) (listing : Listing) : IO (Array Listed) := do
  let some (rows, missing) := listing.select plan.window
    | throw (IO.userError "can't compare offset-naive and offset-aware datetimes")
  if let some w := plan.window then
    App.info s!"Modification window [{← wallText w.modified_from}, {← wallText w.modified_before}): {rows.size} eligible, {listing.rows.size - rows.size - missing} outside, {missing} without a modification time."
  return rows

end PhotoKeeper.Remote
