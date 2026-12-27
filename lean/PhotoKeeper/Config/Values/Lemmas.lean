import PhotoKeeper.Config.Values

namespace PhotoKeeper.Config

/-- Every slash-separated component of a safe relative path is nonempty and differs from both `.`
and `..`. -/
theorem relative_components (s part : String) (safe : safeRelative s = true)
    (member : part ∈ s.splitOn "/") : part ≠ "" ∧ part ≠ "." ∧ part ≠ ".." := by
  simp [safeRelative] at safe
  simpa [and_assoc] using safe.2 part member

end PhotoKeeper.Config
