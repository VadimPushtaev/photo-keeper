import PhotoKeeper.Local.EntryPolicy
namespace PhotoKeeper.Local
/-- For a directory entry, the scanner chooses to descend exactly when recursion is enabled and its
name is outside the exclusion list. Otherwise it skips the directory. -/
@[simp] theorem directory_action (r : Bool) (excluded : List ByteArray) (name : ByteArray) :
    classify r excluded "directory" name =
      (if r && !excluded.contains name then .descend else .skip) := by
  simp [classify]
end PhotoKeeper.Local
