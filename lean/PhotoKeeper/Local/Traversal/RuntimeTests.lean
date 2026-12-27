import PhotoKeeper.Local.Traversal

namespace PhotoKeeper.Local
open Layout

private def file (name : String) : File := ⟨"", name.toUTF8, name.toUTF8, {parts := []}⟩

private def scripted (dir : Directory) : IO ScanBatch := do
  let path := Layout.joinParts dir.parts
  if path == "photos" then
    return ⟨#[file "first"], [⟨["a"], []⟩, ⟨["b"], []⟩]⟩
  if path == "a" then return ⟨#[file "second"], [⟨["leaf"], []⟩]⟩
  if path == "leaf" then return ⟨#[file "third"], []⟩
  if path == "b" then return ⟨#[file "fourth"], []⟩
  throw <| IO.userError "Unexpected directory"

def testTraversal : IO Unit := do
  let seed : Directory := ⟨["photos"], []⟩
  let visit := fun (names : List ByteArray) (f : File) => pure (f.raw :: names)
  let names ← walk scripted visit [seed] []
  unless names.reverse == (["first","second","third","fourth"] : List String).map String.toUTF8 do
    throw <| IO.userError "Directory traversal changed visit order."
  let empty ← walk (fun _ => pure {}) visit [seed] []
  unless empty.isEmpty do throw <| IO.userError "Empty directory produced files."
  let called ← IO.mkRef (#[] : Array ByteArray)
  let interrupted ← (walk scripted (fun () f => do
    called.modify (·.push f.raw)
    if f.raw == "second" then throw (IO.userError "interrupted")) [seed] ()).toBaseIO
  unless !interrupted.isOk && (← called.get) == (#["first","second"] : Array String).map String.toUTF8 do
    throw <| IO.userError "An interrupted walk continued visiting files."

end PhotoKeeper.Local
