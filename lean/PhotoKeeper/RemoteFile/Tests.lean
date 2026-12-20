import PhotoKeeper.RemoteFile

open PhotoKeeper

private def unknown : RemoteFile Int := ⟨"raw/a.jpg".toUTF8, -1, none, none⟩

example : unknown.size = -1 ∧ unknown.modified = none ∧ unknown.checksum = none := by decide
example : ({ unknown with modified := some 0 } : RemoteFile Int).path = unknown.path := rfl
