import PhotoKeeper.Media.Tags.Lemmas
namespace PhotoKeeper.Media
/-- An ExifTool exit code other than 0 or 1 yields no metadata record, whatever output the tool
produced. -/
theorem unusable_exit_cannot_supply_metadata (code : Int) (input : String)
    (bad : code ≠ 0 ∧ code ≠ 1) : metadataRecord code input = none := by
  simp [metadataRecord, bad.1, bad.2, guard]
end PhotoKeeper.Media
