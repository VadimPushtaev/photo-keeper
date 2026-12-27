import PhotoKeeper.Remote.Archive

namespace PhotoKeeper.Remote

@[simp] theorem lookup_hashless (r : Listed) (h : r.checksum = none) (mode : Dating) :
    lookup r mode = .skip := by simp [lookup, h]

theorem verified_digest_matches (kind expected actual : String) (sum : Checksum)
    (h : verifyDigest (some (kind, expected)) actual = .ok sum) :
    expected = actual ∧ sum = (kind, expected) := by
  simp only [verifyDigest] at h
  split at h <;> simp_all

end PhotoKeeper.Remote
