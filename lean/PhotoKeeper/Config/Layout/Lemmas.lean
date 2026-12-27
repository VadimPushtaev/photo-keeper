import PhotoKeeper.Config.Layout

namespace PhotoKeeper.Config

/-- Each recognized date placeholder occurs at most once among the components of a valid layout. -/
theorem valid_parts_counts (parts : List ByteArray) (ok : validParts parts = true)
    (field : ByteArray) (h : field ∈ Layout.Template.fieldNames) :
    parts.countP (· == field) ≤ 1 := by
  simp [validParts] at ok
  exact ok.2 field h

end PhotoKeeper.Config
