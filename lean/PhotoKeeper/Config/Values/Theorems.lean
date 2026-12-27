import PhotoKeeper.Config.Values.Lemmas

namespace PhotoKeeper.Config

/-- A relative subdirectory cannot route a copy outside its configured parent via '..'. -/
theorem relative_subdirectory_stays_below_parent (s : String) (safe : safeRelative s = true) :
    ".." ∉ s.splitOn "/" := fun member => (relative_components s ".." safe member).2.2 rfl

/-- Converting to floating point cannot round an excessive integer rate into the accepted range. -/
theorem whole_rate_accepted_iff (n : Nat) :
    validRate ⟨n, 0⟩ = true ↔ 0 < n ∧ n ≤ maxRateInteger := by simp [validRate]

end PhotoKeeper.Config
