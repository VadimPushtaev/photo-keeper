import PhotoKeeper.Config.Legacy

open PhotoKeeper PhotoKeeper.Config

private def literal (s : String) : Layout := ⟨[(s.toUTF8, s.toUTF8)], none⟩
private def steps := legacySteps "cloud:DCIM" (literal "/photos") (literal "__raw__") true true
  "modified" {raw := true}
example : steps.map (·.kind) = ["copy", "organize"] := by decide
example : steps.map (·.delete_source) = [false, true] := by decide
example : (steps[1]?).map (fun s => s.routes.map Prod.fst) =
    some ["video","png","jpeg_without_camera"] := by decide
