import PhotoKeeper.Layout.Directory.Lemmas

namespace PhotoKeeper.Layout

/-- A path check that starts with `..` reports an escape before consulting the filesystem, whatever
components follow. -/
theorem parent_component_rejected_before_io (fs : FileSystem) (start : Name) (rest : List Name) :
    checkPath fs start ("..".toUTF8 :: rest) = throw WalkError.escape :=
  check_escaping_component _ _ _ _ (by decide)

end PhotoKeeper.Layout
