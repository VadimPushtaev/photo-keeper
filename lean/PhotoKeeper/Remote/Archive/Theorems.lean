import PhotoKeeper.Remote.Archive.Lemmas

namespace PhotoKeeper.Remote

/-- After a batch transfer fails, a verification algorithm can be selected for an entry only if the
remote listing supplied a checksum for that entry. -/
theorem failed_transfer_requires_independent_evidence (r : Listed) (kind)
    (ok : verificationKind r true = .ok kind) : r.checksum ≠ none := by
  intro h
  simp [verificationKind, h] at ok

/-- Any size accepted for a staged download is the size actually observed. If the listing supplied a
nonnegative size, the accepted size also equals that listed size. -/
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

/-- Successful verification against a listed checksum means the measured digest matches its digest
and the result preserves the entire listed checksum. -/
theorem verified_listing_preserves_checksum (sum : Checksum) (actual : String) (out : Checksum)
    (verified : verifyDigest (some sum) actual = .ok out) :
    actual = sum.2 ∧ out = sum := by
  obtain ⟨kind, expected⟩ := sum
  obtain ⟨rfl, h⟩ := verified_digest_matches _ _ _ _ verified
  exact ⟨rfl, h⟩

end PhotoKeeper.Remote
