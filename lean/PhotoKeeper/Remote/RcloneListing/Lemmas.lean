import PhotoKeeper.Remote.RcloneListing
namespace PhotoKeeper.Remote.RcloneListing

/-- Every path returned successfully by the rclone name check satisfies the file path safety rules. -/
theorem checked_path_is_safe (raw path : ByteArray) (label : String)
    (ok : checkName raw label = .ok path) : safeName path = true := by
  unfold checkName at ok
  split at ok <;> simp_all

end PhotoKeeper.Remote.RcloneListing
