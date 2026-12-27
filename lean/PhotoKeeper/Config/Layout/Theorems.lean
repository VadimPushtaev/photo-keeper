import PhotoKeeper.Config.Layout.Lemmas

namespace PhotoKeeper.Config

/-- A valid layout can contain at most one `{year}` component and at most one `{month}` component. -/
theorem valid_layout_has_unambiguous_dates (parts : List ByteArray) (ok : validParts parts = true) :
    parts.countP (· == "{year}".toUTF8) ≤ 1 ∧ parts.countP (· == "{month}".toUTF8) ≤ 1 := by
  constructor
  · exact valid_parts_counts parts ok _ (by simp [Layout.Template.fieldNames])
  · exact valid_parts_counts parts ok _ (by simp [Layout.Template.fieldNames])

end PhotoKeeper.Config
