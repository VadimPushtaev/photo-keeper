import PhotoKeeper.Layout.Scan

open PhotoKeeper.Layout

private def month : Folder := ⟨["archive", "07"], none, some 7⟩
private def video : Folder := ⟨month.parts ++ ["video".toUTF8], none, some 7⟩
private def plan : ScanPlan := Id.run do
  let first := ({} : ScanPlan).addFolders "archive" #[month, video]
  return first.addFolders "." #[month]

example : plan.roots == #[(".".toUTF8, month), ("archive".toUTF8, video)] := by cbv
example : plan.excluded month.parts == ["video".toUTF8] := by cbv
example : video.relativeDirectory (video.parts ++ ["trip".toUTF8]) == some ["trip".toUTF8] := by cbv

example : video.relativeDirectory month.parts = none := by cbv
example : (Folder.mk [] none none).relativeDirectory ["/", "archive"] = none := by cbv
