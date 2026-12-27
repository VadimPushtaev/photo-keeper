import PhotoKeeper.Media.Tags.Lemmas
namespace PhotoKeeper.Media
theorem unusable_exit_cannot_supply_metadata (code : Int) (input : String)
    (bad : code ≠ 0 ∧ code ≠ 1) : metadataRecord code input = none := by
  simp [metadataRecord, bad.1, bad.2, guard]
end PhotoKeeper.Media
