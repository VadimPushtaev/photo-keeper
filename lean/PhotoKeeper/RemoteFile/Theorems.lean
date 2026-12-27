import PhotoKeeper.RemoteFile.Lemmas

namespace PhotoKeeper.RemoteFile

/-- Two remote file records are equal exactly when their paths, sizes, modification times and
checksums all agree. -/
theorem equal_iff_same_listing_fields (a b : RemoteFile τ) :
    a = b ↔ a.path = b.path ∧ a.size = b.size ∧
      a.modified = b.modified ∧ a.checksum = b.checksum := by
  constructor
  · rintro rfl; simp
  · rintro ⟨p, s, m, c⟩; exact ext p s m c

end PhotoKeeper.RemoteFile
