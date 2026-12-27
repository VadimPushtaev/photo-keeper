import PhotoKeeper.Whitespace
import Lean.Data.Json

namespace PhotoKeeper.Media
open Lean

structure Info where
  capture : Option (Int × Int) := none
  hasCamera : Bool := false
  deriving DecidableEq, Repr

def captureTags := ["DateTimeOriginal", "CreationDate", "MediaCreateDate", "CreateDate"]

def candidateDates (tags : Json) : List String := captureTags.filterMap fun tag =>
  (tags.getObjVal? tag >>= Json.getStr?).toOption

def cameraValue : Json → Bool
  | .null | .bool false => false
  | .str text => text.any (!whitespace ·)
  | .num n => n.mantissa != 0
  | .arr xs => !xs.isEmpty
  | .obj xs => !xs.isEmpty
  | .bool true => true

def hasCamera (tags : Json) : Bool :=
  ["Make", "Model"].any fun key => cameraValue ((tags.getObjVal? key).toOption.getD .null)

/-- An unknown or empty file may still supply a valid metadata record with exit status one. -/
def metadataRecord (status : Int) (raw : String) : Option Json := do
  guard (status == 0 || status == 1)
  let rows ← (Json.parse raw >>= Json.getArr?).toOption
  guard (rows.size == 1)
  let obj ← rows[0]?
  guard obj.getObj?.isOk
  return obj

end PhotoKeeper.Media
