import PhotoKeeper.Bindings.Remote.Effects
import PhotoKeeper.Remote.Archive

namespace PhotoKeeper.Bindings.RemoteIO
open LeanPy.Python (Py)
open PhotoKeeper.Remote

structure Archive extends Effects where
  layout : Layout
  mode : Dating
  directories : Array Py

def Archive.open (e : Effects) (layout : Layout) (mode : Dating) : Run Archive := do
  let dirs ← if mode == .captureMonth || mode == .captureYear then
    sequence (← e.host.getAttr "directories")
  else pure #[]
  return ⟨e, layout, mode, dirs⟩

def Archive.target (a : Archive) (r : Listed) (file : Py) : Run Py := do
  let mut captured := none
  if a.mode == .captureMonth || a.mode == .captureYear then
    if let some pair ← optional (← a.ask "capture" #[file, ← Py.ofBool (a.mode == .captureMonth)]) then
      captured := some (← number (← item pair 0), ← number (← item pair 1))
  let some path := destination a.layout a.mode r captured
    | throw (.message s!"No usable date for {← (← a.ask "path" #[← Py.ofBytes r.path]).str}.")
  a.ask "path" #[← Py.ofBytes path]

def Archive.choose (a : Archive) (preferred : Py) (size : Int) (sum : Checksum) : Run (Py × Bool) := do
  let pair ← a.ask "choose" #[preferred, ← Py.ofString (toString size),
    ← Py.ofString sum.1, ← Py.ofString sum.2]
  return (← item pair 0, ← (← item pair 1).toBool)

def Archive.find (a : Archive) (r : Listed) : Run (Option Py) := do
  let some sum := r.checksum | return none
  match lookup r a.mode with
  | .skip => return none
  | .preferred =>
    let (path, same) ← a.choose (← a.target r (← Py.none ())) r.size sum
    return if same then some path else none
  | .search =>
    for dir in a.directories do
      let preferred ← a.ask "child" #[dir, ← Py.ofBytes r.path]
      let alternate ← a.ask "alternate" #[preferred, ← Py.ofString sum.2]
      for candidate in #[preferred, alternate] do
        if let some size ← optional (← a.ask "candidate_size" #[candidate]) then
          if (← number size) == r.size then
            let digest ← a.ask "digest" #[candidate, ← Py.ofString sum.1]
            if (← digest.toString') == sum.2 then
              if ← (← a.target r candidate).eq preferred then
                return some candidate
    return none

def Archive.publish (a : Archive) (r : Listed) (batchFailed : Bool) : Run (Py × Bool × Int) := do
  if batchFailed && r.checksum.isNone then
    discard <| checked (verifySize r true none)
  let staged ← a.ask "staged" #[← Py.ofBytes r.path]
  let size ← (← optional (← a.ask "size" #[staged])).mapM (fun p => liftM (number p))
  let kind ← checked (verifySize r batchFailed size)
  let sum ← checked (verifyDigest r.checksum (← (← a.ask "digest" #[staged, ← Py.ofString kind]).toString'))
  let actual := size.getD 0
  let preferred ← a.target r staged
  let (target, unchanged) ← a.choose preferred actual sum
  if unchanged then return (target, true, actual)
  let stamp ← match r.modified with
    | none => Py.none ()
    | some s => Py.ofString s.iso
  let pair ← a.ask "publish" #[preferred, target, staged, ← Py.ofString (toString actual),
    ← Py.ofString sum.1, ← Py.ofString sum.2, stamp]
  return (← item pair 0, ← (← item pair 1).toBool, actual)

end PhotoKeeper.Bindings.RemoteIO
