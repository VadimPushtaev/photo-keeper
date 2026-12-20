import PhotoKeeper.RemoteFile

namespace PhotoKeeper.RemoteFile

@[ext] theorem ext {a b : RemoteFile τ} (path : a.path = b.path) (size : a.size = b.size)
    (modified : a.modified = b.modified) (checksum : a.checksum = b.checksum) : a = b := by
  cases a; cases b; simp_all

end PhotoKeeper.RemoteFile
