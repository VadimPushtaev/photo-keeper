import PhotoKeeper.Media.Tags
import PhotoKeeper.Storage.Host

namespace PhotoKeeper.Media
open LeanPy.Python

private def date (text : String) : IO (Option (Int × Int)) := do
  let dateText := (text.take 10).toString
  if dateText.toUTF8.data.contains 0 then return none
  let value := dateText.replace ":" "-"
  let dateType ← (← import_ "datetime").getAttr "date"
  let parsed ← try dateType.callMethod "fromisoformat" #[← Py.ofString value] catch e =>
    if Storage.exceptionIs e "ValueError" then return none else throw e
  return some (← (← parsed.getAttr "year").toInt, ← (← parsed.getAttr "month").toInt)

def read (path : ByteArray) : IO Info := do
  let options := ["exiftool", "-j"] ++ captureTags.map ("-" ++ ·) ++ ["-EXIF:Make", "-EXIF:Model"]
  let argv ← options.toArray.mapM Py.ofString
  let result ← try
    Storage.callKw "subprocess" "run" #[← Py.ofList (argv.push (← Storage.pyPath path))]
      #[("capture_output", ← Py.ofBool true), ("text", ← Py.ofBool true), ("check", ← Py.ofBool false)]
  catch e =>
    if !Storage.exceptionIs e "FileNotFoundError" then throw e
    throw <| IO.userError "ExifTool is required for capture dates. Install libimage-exiftool-perl."
  let status ← (← result.getAttr "returncode").toInt
  let bytes ← Storage.fromPath (← result.getAttr "stdout")
  let raw := if bytes.data.contains 0 then "" else (String.fromUTF8? bytes).getD ""
  let some tags := metadataRecord status raw |
    throw <| Storage.pathError ("ExifTool could not inspect ".toUTF8 ++ Storage.name path ++ ".".toUTF8)
  return ⟨← (candidateDates tags).findSomeM? date, hasCamera tags⟩

end PhotoKeeper.Media
