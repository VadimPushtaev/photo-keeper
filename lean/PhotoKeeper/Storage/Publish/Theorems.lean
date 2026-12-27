import PhotoKeeper.Storage.Publish.Lemmas

namespace PhotoKeeper.Storage

/-- After digest verification finds no match, an occupied name is never offered for publication. -/
theorem selected_name_is_free (original alternate : Bool) :
    (vacant original alternate = .original ↔ original = false) ∧
    (vacant original alternate = .alternate ↔ original = true ∧ alternate = false) := by
  cases original <;> cases alternate <;> decide

end PhotoKeeper.Storage
