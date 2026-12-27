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

/-- The resolver used by both cleanup paths cannot authorize removal while an
earlier input has the same folded name, unknown size, or an unknown hash at this size. -/
theorem resolved_absence_excludes_uncertainty (p : Presence) (name : String) (size : Int)
    (sum : Checksum) (digest : String → String)
    (absent : p.containsM (m := Id) name size sum digest = false) :
    p.names.contains name = false ∧ p.bySize.contains (-1) = false ∧
      none ∉ (p.bySize.getD size #[]).toList := by
  obtain ⟨known, h⟩ := resolved_absence_has_check _ _ _ _ _ _ absent
  obtain ⟨hn, hs, hc⟩ := absence_requires_evidence _ _ _ known h
  refine ⟨hn, hs, ?_⟩
  intro member
  obtain ⟨_, _, _, impossible, _⟩ := hc none member
  contradiction

end PhotoKeeper.Remote
