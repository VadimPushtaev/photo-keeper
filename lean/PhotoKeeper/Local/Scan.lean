import PhotoKeeper.Local.EntryPolicy
import PhotoKeeper.Local.Traversal
import PhotoKeeper.Storage.Scan
import PhotoKeeper.Storage.Digest
import PhotoKeeper.Remote.Listing

namespace PhotoKeeper.Local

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
    -- A failed entry-type probe remains a possible file until its turn to visit.
    let kind := if row.errno == 0 then row.kind else "file"
    match classify recursive blocked kind row.name with
    | .descend => children := ⟨parts, rel⟩ :: children
    | .visit => files := files.push ⟨root, Layout.joinParts parts, Layout.joinParts rel, folder⟩
    | .skip => pure ()
  return ⟨files, children.reverse⟩

def scan [Inhabited α] (sources : List Layout) (recursive : Bool)
    (init : α) (visit : α → File → IO α) : IO α := do
  let mut plan : Layout.ScanPlan := {}
  for source in sources do
    plan := plan.addFolders (Layout.joinParts source.root) (← Storage.folders source)
  let visitCurrent := fun (state : α) (f : File) => do
    let mode ← Storage.lstatMode f.raw
    if ← (← Storage.call "stat" "S_ISREG" #[mode]).toBool then visit state f else pure state
  let mut state := init
  for (root, folder) in plan.roots do
    Storage.checkPath root (Layout.joinParts folder.parts)
    state ← walk (fun dir => scanBatch plan folder root dir recursive) visitCurrent [⟨folder.parts, []⟩] state
  return state

def snapshot (sources : List Layout) (recursive : Bool) : IO Remote.Listing := do
  let rows ← scan sources recursive #[] fun rows file => do
    Storage.checkPath file.root file.raw
    let some size ← Storage.size file.raw | throw (Storage.pathError ("Missing file: ".toUTF8 ++ file.raw))
    let digest ← Storage.localDigest file.raw "sha256"
    let entry : Remote.Listed := ⟨⟨file.relative, size, none, some ("sha256", digest)⟩, ← Storage.folded file.relative⟩
    return rows.push entry
  return ⟨rows⟩

end PhotoKeeper.Local
