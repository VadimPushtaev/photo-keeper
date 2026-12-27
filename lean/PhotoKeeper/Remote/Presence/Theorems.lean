import PhotoKeeper.Remote.Presence.Lemmas

namespace PhotoKeeper.Remote

/-- An absent verdict rules out a matching name, unknown size, and every possible
content match at the requested size. Missing evidence cannot authorize cleanup. -/
theorem absence_requires_evidence (p : Presence) (name : String) (size : Int) (known)
    (absent : p.check name size known = .absent) :
    p.names.contains name = false ∧ p.bySize.contains (-1) = false ∧
    ∀ row ∈ (p.bySize.getD size #[]).toList, ∃ kind expected actual,
      row = some (kind, expected) ∧ known.lookup kind = some actual ∧ actual ≠ expected := by
  simp only [Presence.check] at absent
  split at absent
  · contradiction
  · rename_i h
    simp at h
    exact ⟨by simpa using h.1, by simpa using h.2, compareSums_absent _ _ absent⟩

end PhotoKeeper.Remote
