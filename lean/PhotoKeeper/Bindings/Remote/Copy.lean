import PhotoKeeper.Bindings.Remote.Archive
import PhotoKeeper.Remote.Plan

namespace PhotoKeeper.Bindings.RemoteIO
open LeanPy.Python (Py)
open PhotoKeeper.Remote

def selected (e : Effects) (plan : Plan) (l : Listing) : Run (Array Listed) := do
  let some (rows, missing) := l.select plan.window
    | throw (.fatal (← (← (← LeanPy.Python.import_ "builtins").getAttr "TypeError").call
        #[← Py.ofString "can't compare offset-naive and offset-aware datetimes"]))
  if plan.window.isSome then
    e.notify "window" #[← Py.ofInt rows.size, ← Py.ofInt (l.rows.size - rows.size - missing),
      ← Py.ofInt missing]
  return rows

private def pending (a : Archive) (rows : Array Listed) (dryRun : Bool) : Run (Array Listed) := do
  let mut pending := #[]
  for r in rows do
    try
      if let some existing ← a.find r then
        a.notify "unchanged" #[existing, ← Py.ofString (toString r.size)]
      else if dryRun then
        if a.mode == .captureMonth || a.mode == .captureYear then
          a.notify "preview_capture" #[← Py.ofBytes r.path, ← Py.ofString (toString r.size),
            ← Py.ofString (if a.mode == .captureMonth then "date" else "year")]
        else
          a.notify "preview_copy" #[← Py.ofBytes r.path, ← Py.ofString (toString r.size),
            ← a.target r (← Py.none ())]
      else pending := pending.push r
    catch err => a.notify "copy_error" #[← Py.ofBytes r.path, ← err.describe]
  return pending

private def transfer (a : Archive) (rows : Array Listed) (number count : Nat) : Run Unit := do
  let paths ← Py.ofList (← rows.mapM fun r => Py.ofBytes r.path)
  let sizes ← Py.ofList (← rows.mapM fun r => Py.ofString (toString r.size))
  a.notify "begin_batch" #[paths, sizes, ← Py.ofInt number, ← Py.ofInt count]
  let failed ← try
    a.notify "download" #[paths]
    pure false
  catch err =>
    match err with
    | .file ex => a.notify "batch_error" #[ex]; pure true
    | _ => throw err
  for r in rows do
    try
      let (target, same, size) ← a.publish r failed
      if same then a.notify "unchanged" #[target, ← Py.ofString (toString size)]
      else a.notify "copied" #[← Py.ofBytes r.path, target, ← Py.ofString (toString size)]
    catch err => a.notify "copy_error" #[← Py.ofBytes r.path, ← err.describe]
  a.notify "end_batch"

def copy (e : Effects) (plan : Plan) (l : Listing) (dryRun : Bool) : Run Unit := do
  let a : Archive := ⟨e, plan.layout, plan.mode⟩
  let rows ← pending a (← selected e plan l) dryRun
  let count := plan.batchCount rows.size
  for slot in [:count] do transfer a (plan.batch rows slot) (slot + 1) count

end PhotoKeeper.Bindings.RemoteIO
