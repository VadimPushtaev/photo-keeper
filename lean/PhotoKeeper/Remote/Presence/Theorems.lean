import PhotoKeeper.Remote.Presence.Lemmas

namespace PhotoKeeper.Remote

/-- An absent verdict rules out a matching name, unknown size, and every possible
content match at the requested size. The listed or computed digest differs for every row. -/
theorem absence_requires_evidence (p : Presence) (name : String) (size : Int)
    (sum : Checksum) (digest : String → String)
    (absent : p.containsM (m := Id) name size sum digest = false) :
    p.names.contains name = false ∧ p.bySize.contains (-1) = false ∧
    ∀ row ∈ p.bySize.getD size [], ∃ kind expected, row = some (kind, expected) ∧
      ([sum].lookup kind).getD (digest kind) ≠ expected := by
  unfold Presence.containsM at absent
  split at absent
  · contradiction
  · rename_i h
    simp at h
    exact ⟨by simpa using h.1, by simpa using h.2, matches_false_requires_different_content _ _ _ absent⟩

end PhotoKeeper.Remote
