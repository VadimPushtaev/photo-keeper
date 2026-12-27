import PhotoKeeper.Remote.Copy

namespace PhotoKeeper.Remote

private def deleteBatch (client : App.Client) (source : String) (names : Array ByteArray) : IO Bool := do
  App.info s!"Deleting {names.size} verified files from {source}."
  try Transport.deleteFiles client source names catch err =>
    if App.interrupted err then throw err
    App.error s!"Source cleanup failed for {source}: {err}"
    return false
  App.info s!"Deleted {names.size} verified source files."
  return true

def cleanup (client : App.Client) (source : String) (step : App.Step) (listing : Listing)
    (upstream : Presence) (dry : Bool) : IO App.Counts := do
  let plan := stepPlan step
  let a ← ArchiveIO.open client plan.layout plan.mode
  let mut counts := {}
  let mut batch := #[]
  for r in ← selectedRows plan listing do
    let some sum := r.checksum | continue
    try
      let action ← admission (← a.find r) (fun path =>
        upstream.containsM r.folded r.size sum (digest client path)) dry
      match action with
      | .keep => pure ()
      | .preview output =>
        App.infoBytes ("Would delete source file ".toUTF8 ++ r.path ++
          " after verifying its output ".toUTF8 ++ output)
        counts := {counts with sourceDeletePlanned := counts.sourceDeletePlanned + 1}
      | .delete _ => batch := batch.push r.path
    catch err =>
      if App.interrupted err then throw err
      App.errorBytes ("Cannot verify output copy for source cleanup of ".toUTF8 ++ r.path ++ ": ".toUTF8 ++ Storage.errorBytes err)
      counts := {counts with failed := counts.failed + 1}
    if batch.size == plan.batchSize then
      if !(← deleteBatch client source batch) then return {counts with failed := counts.failed + 1}
      counts := {counts with sourceDeleted := counts.sourceDeleted + batch.size}
      batch := #[]
  unless batch.isEmpty do
    if !(← deleteBatch client source batch) then return {counts with failed := counts.failed + 1}
    counts := {counts with sourceDeleted := counts.sourceDeleted + batch.size}
  return counts

end PhotoKeeper.Remote
