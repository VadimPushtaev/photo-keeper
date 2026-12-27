import PhotoKeeper.Remote.Archive.Lemmas

namespace PhotoKeeper.Remote

theorem failed_transfer_requires_independent_evidence (r : Listed) (size kind)
    (ok : verifySize r true size = .ok kind) : r.checksum ≠ none := by
  intro h
  simp [verifySize, h, bind, Except.bind, throw, MonadExceptOf.throw] at ok

theorem verified_listing_preserves_checksum (sum : Checksum) (actual : String) (out : Checksum)
    (verified : verifyDigest (some sum) actual = .ok out) :
    actual = sum.2 ∧ out = sum := by
  obtain ⟨kind, expected⟩ := sum
  obtain ⟨rfl, h⟩ := verified_digest_matches _ _ _ _ verified
  exact ⟨rfl, h⟩

end PhotoKeeper.Remote
