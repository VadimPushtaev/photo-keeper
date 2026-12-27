import PhotoKeeper.Bindings.Remote.Copy

namespace PhotoKeeper.Bindings.RemoteIO
open LeanPy.Python (Py)
open PhotoKeeper.Remote

private def absent (a : Archive) (p : Presence) (r : Listed) (sum : Checksum) (path : Py) : Run Bool := do
  let mut known := [sum]
  -- Each hash request resolves a previously unknown algorithm from this size bucket.
  for _ in [:(p.bySize.getD r.size #[]).size + 1] do
    match p.check r.folded r.size known with
    | .present => return false
    | .absent => return true
    | .hash kind =>
      let actual ← a.ask "digest" #[path, ← Py.ofString kind]
      known := (kind, ← actual.toString') :: known
  throw (.message "Upstream checksum comparison did not finish.")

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
      let some raw ← a.find r | continue
      match admission true (← absent a upstream r sum raw) dryRun with
      | .keep => pure ()
      | .preview => a.notify "preview_delete" #[← Py.ofBytes r.path, raw]
      | .delete => batch := batch.push (← Py.ofBytes r.path)
    catch err => a.notify "verify_error" #[← Py.ofBytes r.path, ← err.describe]
    if batch.size == plan.batchSize then
      if !(← deleteBatch e batch) then return
      batch := #[]
  unless batch.isEmpty do discard (deleteBatch e batch)

end PhotoKeeper.Bindings.RemoteIO
