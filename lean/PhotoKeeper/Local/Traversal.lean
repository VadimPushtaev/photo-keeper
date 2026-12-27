import PhotoKeeper.Layout.Folders

namespace PhotoKeeper.Local

structure File where
  root : ByteArray
  raw : ByteArray
  relative : ByteArray
  folder : Layout.Folder

structure Directory where
  parts : List ByteArray
  relative : List ByteArray

structure ScanBatch where
  files : Array File := #[]
  children : List Directory := []
  deriving Inhabited

/-- A live directory can grow while being read. Each transition consumes one finite batch. -/
partial def walk [Inhabited α] (read : Directory → IO ScanBatch) (visit : α → File → IO α)
    (todo : List Directory) (state : α) : IO α := do
  let current :: rest := todo | return state
  let batch ← read current
  let next ← batch.files.foldlM visit state
  walk read visit (batch.children ++ rest) next

end PhotoKeeper.Local
