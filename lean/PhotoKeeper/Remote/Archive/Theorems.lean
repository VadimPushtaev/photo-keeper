import PhotoKeeper.Remote.Archive.Lemmas

namespace PhotoKeeper.Remote

theorem failed_transfer_requires_independent_evidence (r : Listed) (kind)
    (ok : verificationKind r true = .ok kind) : r.checksum ≠ none := by
  intro h
  simp [verificationKind, h] at ok

theorem accepted_size_was_observed (r : Listed) (observed : Option Int) (accepted : Int)
    (ok : verifiedSize r observed = .ok accepted) :
    observed = some accepted ∧ (0 ≤ r.size → accepted = r.size) := by
  cases observed with
  | none => contradiction
  | some n =>
    by_cases h : 0 ≤ r.size ∧ r.size ≠ n
    · simp [verifiedSize, h, bind, Except.bind, throw] at ok
    · simp [verifiedSize, h, pure, Except.pure] at ok
      subst n
      exact ⟨rfl, fun hn => Eq.symm (by simpa [hn] using h)⟩

theorem verified_listing_preserves_checksum (sum : Checksum) (actual : String) (out : Checksum)
    (verified : verifyDigest (some sum) actual = .ok out) :
    actual = sum.2 ∧ out = sum := by
  obtain ⟨kind, expected⟩ := sum
  obtain ⟨rfl, h⟩ := verified_digest_matches _ _ _ _ verified
  exact ⟨rfl, h⟩

end PhotoKeeper.Remote
