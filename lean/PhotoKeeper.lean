import LeanPy.Export
import PhotoKeeper.PythonFS

namespace PhotoKeeper.Bindings
open LeanPy

/-- UTF-8 octets preserve POSIX names that Python represents with surrogate escapes. -/
structure LayoutInput where
  components : List (List Nat × List Nat)
  base : Option (List (List Nat))

derive_python LayoutInput

private def bytes (s : List Nat) : ByteArray := ⟨s.toArray.map Nat.toUInt8⟩
@[python "make_layout"] def makeLayout (input : LayoutInput) : Layout :=
  ⟨input.components.map (fun (p, folded) => (bytes p, bytes folded)), input.base.map (·.map bytes)⟩

@[python "field_names"] def fieldNames (_ : Unit) : List String :=
  Layout.Template.fieldNames.map String.fromUTF8!

@[python "layout_fields"] def fields (l : Layout) : List String :=
  l.fields.map String.fromUTF8!

private def pathBytes (path : ByteArray) : IO LeanPy.Python.Py := do
  LeanPy.Python.init ()
  LeanPy.Python.Py.ofBytes path

@[python "layout_root"] def root (l : Layout) : IO LeanPy.Python.Py := pathBytes (Layout.joinParts l.root)

/-- Text preserves Python integer precision across the lean.py scalar ABI. -/
@[python "layout_render"] def render (l : Layout) (year month : String) : IO LeanPy.Python.Py :=
  pathBytes (Layout.joinParts (l.render year.toInt! month.toInt!))

@[python "layout_overlaps"] def overlaps (a b : Layout) : UInt8 :=
  (a.overlaps b).toUInt8

@[python "layout_folders"] def folders (l : Layout) : IO LeanPy.Python.Py :=
  Layout.foldersPy l

end PhotoKeeper.Bindings

#export_python_registry "PhotoKeeper"
