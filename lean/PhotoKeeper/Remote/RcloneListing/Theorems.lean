import PhotoKeeper.Remote.RcloneListing.Lemmas
namespace PhotoKeeper.Remote.RcloneListing

theorem unsafe_name_never_parses (path : ByteArray) (unsafeName : safeName path = false)
    (raw : ByteArray) (label : String) : checkName raw label ≠ .ok path := by
  intro ok
  have safe := checked_path_is_safe raw path label ok
  simp [unsafeName] at safe

end PhotoKeeper.Remote.RcloneListing
