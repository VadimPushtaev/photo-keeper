import PhotoKeeper.Remote.Listing
import PhotoKeeper.Storage.Host

namespace PhotoKeeper.Remote
open LeanPy.Python (Py)

private def integer (value : Py) (key : String) : IO Int := do (← value.getAttr key).toInt

/-- Preserve calendar fields and subsecond precision while ordering fixed-offset ISO timestamps. -/
def stamp (dt : Py) : IO Stamp := do
  let ordinal ← (← dt.callMethod "toordinal" #[]).toInt
  let wall := (((ordinal * 24 + (← integer dt "hour")) * 60 + (← integer dt "minute")) * 60 +
    (← integer dt "second")) * 1000000 + (← integer dt "microsecond")
  let offset ← dt.callMethod "utcoffset" #[]
  let (zone, delta) ← if ← offset.is_ (← Py.none ()) then pure (0, none) else do
    let us := ((← integer offset "days") * 86400 + (← integer offset "seconds")) * 1000000 +
      (← integer offset "microseconds")
    pure ((us + 86400000000 + 2).toNat, some us)
  return ⟨(wall, zone, delta), ← integer dt "year", ← integer dt "month",
    ← (← dt.callMethod "isoformat" #[]).toString'⟩

def isoDatetime (text : Py) : IO Py := do
  let dt ← (← LeanPy.Python.import_ "datetime").getAttr "datetime"
  dt.callMethod "fromisoformat" #[text]

/-- A provider's naive modification time is interpreted as UTC for setting archive mtime. -/
def setListedMtime (staged : ByteArray) (value : Stamp) : IO Unit := do
  let mut dt ← isoDatetime (← Py.ofString value.iso)
  if ← (← dt.getAttr "tzinfo").is_ (← Py.none ()) then
    let utc ← (← (← LeanPy.Python.import_ "datetime").getAttr "timezone").getAttr "utc"
    dt ← (← dt.getAttr "replace").callKw #[] #[("tzinfo", utc)]
  let t ← dt.callMethod "timestamp" #[]
  discard <| Storage.call "os" "utime" #[← Storage.pyPath staged, ← Py.ofTuple #[t, t]]

end PhotoKeeper.Remote
