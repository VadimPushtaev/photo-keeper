import Lean.Data.Json
import LeanPy.Attr
import LeanPy.Python
import PhotoKeeper.Layout.Scan

namespace PhotoKeeper.Bindings
open LeanPy Layout

@[python "archive_directories"] def archiveDirectories (plan : Layout.ScanPlan) : IO (Array Python.Py) :=
  plan.roots.mapM fun (_, folder) => Python.Py.ofBytes (joinParts folder.parts)

@[python "scan_roots"] def scanRoots (plan : Layout.ScanPlan) : IO (Array (Python.Py × Python.Py)) :=
  plan.roots.mapM fun (root, folder) => do
    return (← Python.Py.ofBytes root, ← Python.Py.ofBytes (joinParts folder.parts))

private def scanFolder (plan : Layout.ScanPlan) (slot : Nat) : IO Folder :=
  match plan.roots[slot]? with
  | some (_, folder) => pure folder
  | none => throw <| IO.userError "Unknown scan root"

@[python "scan_directory"] def scanDirectory (plan : Layout.ScanPlan) (slot : Nat)
    (components : String) : IO (Python.Py × Array Python.Py) := do
  let parts : List (Array Nat) ← IO.ofExcept (Lean.Json.parse components >>= Lean.fromJson?)
  let directory := parts.map fun p => ByteArray.mk (p.map Nat.toUInt8)
  let some relative := (← scanFolder plan slot).relativeDirectory directory
    | throw <| IO.userError "Directory is outside the selected scan root"
  return (← Python.Py.ofBytes (joinParts relative),
          ← (plan.excluded directory).toArray.mapM Python.Py.ofBytes)

@[python "layout_destination_directory"] def destination_directory (output : Layout) (plan : Layout.ScanPlan)
    (slot : Nat) (year month : String) : IO Python.Py := do
  let parts := (← scanFolder plan slot).renderDestination output year.toInt! month.toInt!
  Python.Py.ofBytes (joinParts parts)

end PhotoKeeper.Bindings
