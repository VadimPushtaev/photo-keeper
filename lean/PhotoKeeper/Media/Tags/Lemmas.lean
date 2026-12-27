import PhotoKeeper.Media.Tags
namespace PhotoKeeper.Media
theorem candidate_dates_are_strings (tags : Lean.Json) (date : String) :
    date ∈ candidateDates tags ↔ ∃ k ∈ captureTags,
      (tags.getObjVal? k >>= Lean.Json.getStr?).toOption = some date := by
  simp [candidateDates]
end PhotoKeeper.Media
