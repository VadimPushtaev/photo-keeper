import PhotoKeeper.Storage.Publish.Lemmas

namespace PhotoKeeper.Storage

/-- The publisher's filename choice is the original name exactly when it is free, and the alternate
name exactly when the original is occupied and the alternate is free. -/
theorem selected_name_is_free (original alternate : Bool) :
    (vacant original alternate = .original ↔ original = false) ∧
    (vacant original alternate = .alternate ↔ original = true ∧ alternate = false) := by
  cases original <;> cases alternate <;> decide

end PhotoKeeper.Storage
