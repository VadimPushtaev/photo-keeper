import PhotoKeeper.Storage.Host
import Lean.Data.Json

namespace PhotoKeeper.Config.Host
open LeanPy.Python

def pathParts (raw : ByteArray) : IO Layout := do
  let parts ← (Storage.parts raw).mapM fun p => do
    return (p, Storage.fromHex (← Storage.folded p))
  return ⟨parts, none⟩

private def osPath (obj : Py) : IO ByteArray := do
  Storage.fromPath (← Storage.call "os" "fspath" #[obj])

private def pathObj (raw : ByteArray) : IO Py := do
  Storage.call "pathlib" "Path" #[← Storage.pyPath raw]

def expandedPath (raw : ByteArray) : IO Layout := do
  if raw[0]? != some 126 then return ← pathParts raw
  pathParts (← osPath (← (← pathObj raw).callMethod "expanduser" #[]))

def configDirectory (raw : ByteArray) : IO ByteArray := do
  let path ← (← pathObj raw).callMethod "resolve" #[]
  osPath (← path.getAttr "parent")

def reprText (s : String) : IO String := do (← Py.ofString s).repr

def isAlnum (s : String) : IO Bool := do
  (← (← Py.ofString s).callMethod "isalnum" #[]).toBool

def casefold (s : String) : IO String := do
  (← (← Py.ofString s).callMethod "casefold" #[]).toString'

end PhotoKeeper.Config.Host
