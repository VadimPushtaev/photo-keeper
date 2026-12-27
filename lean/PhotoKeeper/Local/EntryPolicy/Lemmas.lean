import PhotoKeeper.Local.EntryPolicy
namespace PhotoKeeper.Local
@[simp] theorem directory_action (r : Bool) (excluded : List ByteArray) (name : ByteArray) :
    classify r excluded "directory" name =
      (if r && !excluded.contains name then .descend else .skip) := by
  simp [classify]
end PhotoKeeper.Local
