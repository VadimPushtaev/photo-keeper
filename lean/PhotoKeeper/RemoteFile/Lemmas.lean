import PhotoKeeper.RemoteFile

namespace PhotoKeeper.RemoteFile

/-- Two remote file records are equal if they have the same path, size, modification time and
checksum. -/
@[ext] theorem ext {a b : RemoteFile τ} (path : a.path = b.path) (size : a.size = b.size)
    (modified : a.modified = b.modified) (checksum : a.checksum = b.checksum) : a = b := by
  cases a; cases b; simp_all

end PhotoKeeper.RemoteFile
