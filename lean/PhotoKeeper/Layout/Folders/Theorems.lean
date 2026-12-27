import PhotoKeeper.Layout.Directory.Lemmas
import PhotoKeeper.Layout.Folders.Lemmas

namespace PhotoKeeper.Layout

open Template (datePart fieldNames)

/-- Capturing a valid year directory followed by a valid month directory records both parsed values,
regardless of the starting dates. -/
theorem year_then_month_captures_both (dates : Dates) (year month : Name) (y m : Nat)
    (hy : datePart "{year}" year = some y) (hm : datePart "{month}" month = some m) :
    ((capture dates "{year}" year).bind (capture · "{month}" month)) =
      some { year := some y, month := some m } := by
  rw [capture_year dates year y hy]
  exact capture_month _ month m hm

/-- If a directory name cannot be parsed for the date field being matched, capturing it returns no
dates. -/
theorem invalid_entry_never_captures (dates : Dates) (field name : Name)
    (h : datePart field name = none) : capture dates field name = none := by simp [capture, h]

/-- If a name does not match the date field, the scan skips that entry even when the filesystem
reported an error for it. -/
theorem invalid_name_skips_entry_error (parent field name : Name)
    (err : Option Nat) (dates : Dates) (h : datePart field name = none) :
    entryDates parent field dates (name, err) = pure none := by
  simp [entryDates, invalid_entry_never_captures _ _ _ h]

/-- If an entry matches the date field but inspecting it reported an OS error, the scan returns that
error number and the entry's full path. -/
theorem matching_entry_propagates_error (parent field name : Name) (dates updated : Dates)
    (number : Nat) (h : capture dates field name = some updated) :
    entryDates parent field dates (name, some number) = .error (.os number (joinPart parent name)) := by
  simp [entryDates, h]
  rfl

/-- Once all template components have been matched, finding a directory appends exactly one folder
with the matched path and captured dates to the results. -/
theorem complete_directory_appends_one_folder (fs : FileSystem) (root : List Name)
    (relative : List Name) (dates : Dates) (found : Array Folder)
    (h : fs.kind (relative.foldl joinPart (joinParts root)) = pure .directory) :
    collectFolders fs root [] relative dates found =
      pure (found.push ⟨root ++ relative, dates.year, dates.month⟩) := by
  simp [collectFolders, h]

/-- Once all template components have been matched, finding a non-directory leaves the accumulated
folders unchanged. -/
theorem complete_non_directory_is_skipped (fs : FileSystem) (root : List Name)
    (relative : List Name) (dates : Dates) (found : Array Folder) (kind : FileKind)
    (hk : kind ≠ .directory) (h : fs.kind (relative.foldl joinPart (joinParts root)) = pure kind) :
    collectFolders fs root [] relative dates found = pure found := by
  simp [collectFolders, h, hk]

/-- If the interrupt check succeeds and the next template component is `..`, folder discovery
reports an escape before looking up that component. -/
theorem parent_step_rejected_before_lookup (fs : FileSystem) (root : List Name)
    (relative rest : List Name) (dates : Dates) (found : Array Folder)
    (h : fs.interrupt = pure ()) :
    collectFolders fs root (".." :: rest) relative dates found = throw WalkError.escape := by
  have literal : fieldNames.contains (".." : Name) = false := by decide
  rw [collectFolders, h]
  simp only [pure_bind, literal, Bool.false_eq_true, ↓reduceIte]
  rfl

end PhotoKeeper.Layout
