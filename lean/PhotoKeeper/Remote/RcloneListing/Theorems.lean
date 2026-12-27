import PhotoKeeper.Remote.RcloneListing.Lemmas
namespace PhotoKeeper.Remote.RcloneListing

theorem unsafe_name_never_parses (raw : Candidate) (path : ByteArray) (unsafeName : safeName path = false) :
    ∀ r : Listed, r.path = path → parse raw ≠ .ok r := by
  intro r heq h
  have safe := parsed_path_is_safe raw r h
  simp [heq, unsafeName] at safe

end PhotoKeeper.Remote.RcloneListing
