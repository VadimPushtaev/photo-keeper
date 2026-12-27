import PhotoKeeper.Storage.Scan
import PhotoKeeper.Storage.Digest
import PhotoKeeper.Remote.Listing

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

def skipName (n : ByteArray) : Bool := ".photo-keeper".toUTF8.data.toList.isPrefixOf n.data.toList

/-- Process one finite directory. Child folders belonging to another layout never enter this walk. -/
def scanBatch (plan : Layout.ScanPlan) (folder : Layout.Folder) (root : ByteArray)
    (dir : Directory) (recursive : Bool) : IO ScanBatch := do
  let path := Layout.joinParts dir.parts
  let rows ← try Storage.entries path catch e =>
    if Storage.exceptionIs e "FileNotFoundError" then return {} else throw e
  let blocked := plan.excluded dir.parts
  let mut files := #[]
  let mut children := []
  for row in rows do
    let parts := dir.parts ++ [row.name]
    let rel := dir.relative ++ [row.name]
    if row.errno != 0 then throw (← Storage.entryError (Layout.joinParts parts) row.errno)
    if row.kind == "directory" then
      if recursive && !blocked.contains row.name then children := ⟨parts, rel⟩ :: children
    else if row.kind == "file" && !skipName row.name then
      files := files.push ⟨root, Layout.joinParts parts, Layout.joinParts rel, folder⟩
  return ⟨files, children.reverse⟩

/-- A live directory can grow while being read. Each transition consumes one finite batch. -/
private partial def walk [Inhabited α] (plan : Layout.ScanPlan) (folder : Layout.Folder)
    (root : ByteArray) (recursive : Bool) (visit : α → File → IO α)
    (todo : List Directory) (state : α) : IO α := do
  let current :: rest := todo | return state
  let batch ← scanBatch plan folder root current recursive
  let next ← batch.files.foldlM visit state
  walk plan folder root recursive visit (batch.children ++ rest) next

def scan [Inhabited α] (sources : List Layout) (recursive : Bool)
    (init : α) (visit : α → File → IO α) : IO α := do
  let mut plan : Layout.ScanPlan := {}
  for source in sources do
    plan := plan.addFolders (Layout.joinParts source.root) (← Storage.folders source)
  let mut state := init
  for (root, folder) in plan.roots do
    Storage.checkPath root (Layout.joinParts folder.parts)
    state ← walk plan folder root recursive visit [⟨folder.parts, []⟩] state
  return state

def snapshot (sources : List Layout) (recursive : Bool) : IO Remote.Listing := do
  let rows ← scan sources recursive #[] fun rows file => do
    Storage.checkPath file.root file.raw
    let some size ← Storage.size file.raw | throw (IO.userError s!"Missing file: {Storage.pathText file.raw}")
    let digest ← Storage.localDigest file.raw "sha256"
    let entry : Remote.Listed := ⟨⟨file.relative, size, none, some ("sha256", digest)⟩, ← Storage.folded file.relative⟩
    return rows.push entry
  return ⟨rows⟩

end PhotoKeeper.Local
