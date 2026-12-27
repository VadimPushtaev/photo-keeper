import PhotoKeeper.Remote.Presence.Lemmas

namespace PhotoKeeper.Remote

/-- If the upstream check reports a file absent, the index has no matching name and no entry of
unknown size. Every row of the requested size has a checksum that differs from the file's supplied
or computed digest for that algorithm. -/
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
