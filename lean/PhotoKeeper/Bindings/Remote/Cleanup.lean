import PhotoKeeper.Bindings.Remote.Copy

namespace PhotoKeeper.Bindings.RemoteIO
open LeanPy.Python (Py)
open PhotoKeeper.Remote

private def deleteBatch (e : Effects) (paths : Array Py) : Run Bool := do
  try
    e.notify "delete" #[← Py.ofList paths]
    return true
  catch err =>
    e.notify "delete_error" #[← err.describe]
    return false

def cleanup (e : Effects) (plan : Plan) (l : Listing) (upstream : Presence) (dryRun : Bool) : Run Unit := do
  let a : Archive := ⟨e, plan.layout, plan.mode⟩
  let mut batch := #[]
  for r in ← selected e plan l do
    try
      let some sum := r.checksum | continue
      let decision ← admission (← a.find r) (fun raw =>
        upstream.containsM r.folded r.size sum fun kind => do
          (← a.ask "digest" #[raw, ← Py.ofString kind]).toString') dryRun
      match decision with
      | .keep => pure ()
      | .preview raw => a.notify "preview_delete" #[← Py.ofBytes r.path, raw]
      | .delete _ => batch := batch.push (← Py.ofBytes r.path)
    catch err => a.notify "verify_error" #[← Py.ofBytes r.path, ← err.describe]
    if batch.size == plan.batchSize then
      if !(← deleteBatch e batch) then return
      batch := #[]
  unless batch.isEmpty do discard (deleteBatch e batch)

end PhotoKeeper.Bindings.RemoteIO
