import PhotoKeeper.Remote.ArchiveIO
import PhotoKeeper.Remote.Messages

namespace PhotoKeeper.Remote

private def unchanged (path : ByteArray) (size : Int) : IO Unit :=
  App.infoBytes ("Already verified: ".toUTF8 ++ path ++ s!" ({formatSize size})".toUTF8)

private def copyError (r : Listed) (err : IO.Error) : IO Unit := do
  if App.interrupted err then throw err
  App.errorBytes ("Cannot copy ".toUTF8 ++ r.path ++ ": ".toUTF8 ++ Storage.errorBytes err)

private def pendingRows (a : ArchiveIO) (rows : Array Listed) (dry : Bool) :
    IO (App.Counts × Array Listed) := do
  let mut result := {}
  let mut pending := #[]
  for r in rows do
    try
      match planCopy a.mode (← a.find r) dry with
      | .unchanged path =>
        unchanged path r.size
        result := {result with unchanged := result.unchanged + 1}
      | .previewCapture precision =>
        App.infoBytes ("Would download ".toUTF8 ++ r.path ++ s!" ({formatSize r.size}) to check its capture {precision}.".toUTF8)
        result := {result with planned := result.planned + 1}
      | .previewTarget =>
        let target ← a.target r none
        App.infoBytes ("Would check and copy ".toUTF8 ++ r.path ++ s!" ({formatSize r.size}) into ".toUTF8 ++ Storage.parent target)
        result := {result with planned := result.planned + 1}
      | .download => pending := pending.push r
    catch err =>
      copyError r err
      result := {result with failed := result.failed + 1}
  return (result, pending)

private def receive (a : ArchiveIO) (source : String) (rows : Array Listed) (staging : ByteArray) :
    IO App.Counts := do
  let mut result := {}
  let failed ← try
    Transport.download a.client source staging (rows.map (·.path))
    pure false
  catch err =>
    unless (toString err).startsWith "rclone copy failed (exit " ||
        (toString err).startsWith "rclone is required" do throw err
    App.warn s!"rclone batch reported an error: {err}"
    pure true
  App.info "Verifying and filing the downloaded batch."
  for r in rows do
    try
      let (target, same, size) ← a.publish staging r failed
      if same then
        unchanged target size
        result := {result with unchanged := result.unchanged + 1}
      else
        App.infoBytes ("Copied ".toUTF8 ++ r.path ++ s!" ({formatSize size}) to ".toUTF8 ++ target)
        result := {result with copied := result.copied + 1}
    catch err =>
      copyError r err
      result := {result with failed := result.failed + 1}
  return result

private def transfer (a : ArchiveIO) (source : String) (rows : Array Listed) (n count : Nat) :
    IO App.Counts := do
  App.infoBytes (batchMessage rows n count)
  let temp ← Storage.callKw "tempfile" "TemporaryDirectory" #[]
    #[("dir", ← Storage.pyPath a.root), ("prefix", ← LeanPy.Python.Py.ofString ".photo-keeper-")]
  try receive a source rows (← Storage.fromPath (← temp.getAttr "name"))
  finally discard <| temp.callMethod "cleanup" #[]

def stepPlan (step : App.Step) : Plan :=
  ⟨step.destination, dating step.destination (step.date_source == "capture"), step.window, 16⟩

def copy (client : App.Client) (source : String) (step : App.Step) (listing : Listing) (dry : Bool) :
    IO App.Counts := do
  let plan := stepPlan step
  let a ← ArchiveIO.open client plan.layout plan.mode
  let (counts, pending) ← pendingRows a (← selectedRows plan listing) dry
  let count := plan.batchCount pending.size
  let mut counts := counts
  for i in [:count] do counts := counts.add (← transfer a source (plan.batch pending i) (i+1) count)
  return counts

end PhotoKeeper.Remote
