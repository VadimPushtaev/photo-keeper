import Lean.Data.Json
import PhotoKeeper.Layout.Folders

namespace PhotoKeeper.Layout
open Lean (Json FromJson ToJson fromJson? toJson)

-- Path text crosses as UTF-8 octets with surrogatepass, including Python's escaped filenames.
private instance : FromJson UInt8 where
  fromJson? j := do
    let n ← j.getNat?
    if n < 256 then return n.toUInt8 else throw "expected a byte"
private instance : FromJson ByteArray := ⟨fun j => ByteArray.mk <$> fromJson? j⟩
private instance : ToJson ByteArray := ⟨fun b => toJson (b.data.map UInt8.toNat)⟩
deriving instance FromJson for PhotoKeeper.Layout
deriving instance ToJson for Dates, Folder, WalkError

private def decode [FromJson α] (text : String) : Except String α := Json.parse text >>= fromJson?
@[export pk_make] def makeABI (text : String) : Except String Layout := decode text
@[export pk_root] def rootABI (l : Layout) := joinParts l.root
@[export pk_render] def renderABI (l : Layout) (dates : String) : Except String Name := do
  let (year, month) : Int × Int ← decode dates
  return joinParts (l.render year month)
@[export pk_overlaps] def overlapsABI (a b : Layout) := a.overlaps b
private def fieldStrings (fields : List Name) := (toJson (fields.map String.fromUTF8!)).compress
@[export pk_fields] def fieldsABI (l : Layout) := fieldStrings l.fields
@[export pk_field_names] def fieldNamesABI (_ : Unit) := fieldStrings Template.fieldNames

-- Only filesystem primitives call back into Python. Its exception stays pending on failure.
@[extern "pk_fs_call"] private opaque hostCall (callback thread : USize) (path : @& Name)
    (pattern : @& String) : BaseIO String
@[extern "pk_check_signals"] private opaque checkSignals (thread : USize) : BaseIO Bool

private def fileSystem (kind entries thread : USize) : FileSystem where
  kind path := do
    match ← hostCall kind thread path "" with
    | "other" => return .other
    | "directory" => return .directory
    | "symlink" => return .symlink
    | _ => throw .host
  entries path pattern := do
    let text ← hostCall entries thread path pattern
    if text.isEmpty then throw .host
    match decode text with
    | .ok rows => return rows
    | .error _ => throw .host
  interrupt := do if ← checkSignals thread then throw .host

@[export pk_folders] def foldersABI (l : Layout) (kind entries thread : USize) : BaseIO String := do
  match ← (folders l (fileSystem kind entries thread)).toBaseIO with
  | .ok rows => return (toJson rows).compress
  | .error e => return (toJson e).compress

end PhotoKeeper.Layout
