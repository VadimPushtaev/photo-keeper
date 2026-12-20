import PhotoKeeper.Bindings.Window
import PhotoKeeper.Bindings.Step
import LeanPy.Export
import PhotoKeeper.PythonFS

namespace PhotoKeeper.Bindings
open LeanPy

private def bytes (s : List Nat) : ByteArray := ⟨s.toArray.map Nat.toUInt8⟩

/-- The connector supplies the original and case-folded octets for each component. -/
@[python "make_layout"] def makeLayout
    (components : List (List Nat × List Nat)) (base : Option (List (List Nat))) : Layout :=
  ⟨components.map (fun (p, folded) => (bytes p, bytes folded)), base.map (·.map bytes)⟩

@[python "field_names"] def fieldNames (_ : Unit) : List String :=
  Layout.Template.fieldNames.map String.fromUTF8!

@[python "layout_fields"] def fields (l : Layout) : List String :=
  l.fields.map String.fromUTF8!

@[python "path_bytes"] def pathBytes (path : ByteArray) : IO LeanPy.Python.Py := do
  LeanPy.Python.init ()
  LeanPy.Python.Py.ofBytes path

@[python "layout_root"] def root (l : Layout) : IO LeanPy.Python.Py := pathBytes (Layout.joinParts l.root)

/-- Text preserves Python integer precision across the lean.py scalar ABI. -/
@[python "layout_render"] def render (l : Layout) (year month : String) : IO LeanPy.Python.Py :=
  pathBytes (Layout.joinParts (l.render year.toInt! month.toInt!))

@[python "layout_overlaps"] def overlaps (layout other : Layout) : UInt8 :=
  (layout.overlaps other).toUInt8

derive_python Layout.Folder

@[python "layout_folders"] def folders (l : Layout) : IO (Array Layout.Folder × Option LeanPy.Python.Py) :=
  Layout.foldersPy l

end PhotoKeeper.Bindings

#export_python_registry "PhotoKeeper"
