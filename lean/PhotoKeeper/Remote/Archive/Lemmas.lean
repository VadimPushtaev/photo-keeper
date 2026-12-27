import PhotoKeeper.Remote.Archive

namespace PhotoKeeper.Remote

/-- A listing entry without a checksum skips the archive lookup for every date mode. -/
@[simp] theorem lookup_hashless (r : Listed) (h : r.checksum = none) (mode : Dating) :
    lookup r mode = .skip := by simp [lookup, h]

/-- If verification succeeds against a listed algorithm and expected digest, the measured digest
equals the expected one and the returned checksum is the original algorithm and digest. -/
theorem verified_digest_matches (kind expected actual : String) (sum : Checksum)
    (h : verifyDigest (some (kind, expected)) actual = .ok sum) :
    expected = actual ∧ sum = (kind, expected) := by
  simp only [verifyDigest] at h
  split at h <;> simp_all

end PhotoKeeper.Remote
