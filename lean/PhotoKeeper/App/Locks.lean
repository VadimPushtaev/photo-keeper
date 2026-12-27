import PhotoKeeper.App.Workflow
import PhotoKeeper.Lock.Registry
import PhotoKeeper.Config.Step

namespace PhotoKeeper.App

def validatedRoots (steps : List Step) : IO (List ByteArray) := do
  let roots := (steps.flatMap lockRoots).eraseDups
  let ordered := roots.mergeSort fun x y => decide (x.map (·.data.toList) ≤ y.map (·.data.toList))
  for parts in ordered do
    let path := Layout.joinParts parts
    unless ← Storage.isDir path do
      throw <| pathError ("Destination root must already exist: ".toUTF8 ++ path)
    let anchor := parts.head?.filter Layout.isAnchor
    Storage.checkPath (Layout.joinParts anchor.toList) path
  return ordered.map Layout.joinParts

def withChainLocks (chain : Chain) (dry : Bool) (action : IO α) : IO α := do
  let roots ← validatedRoots chain.steps
  if dry then return ← action
  let plan ← chain.steps.mapM Config.planStep
  Lock.withRoots roots <| Lock.withRecord ⟨chain.name, Paths.lockAccesses plan []⟩ action

end PhotoKeeper.App
