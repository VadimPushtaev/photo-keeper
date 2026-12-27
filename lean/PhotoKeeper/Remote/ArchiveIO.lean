import PhotoKeeper.Remote.Provider
import PhotoKeeper.Remote.Timestamp
import PhotoKeeper.Remote.Archive
import PhotoKeeper.Media.Read
import PhotoKeeper.Storage.Publish
import PhotoKeeper.Storage.Scan

namespace PhotoKeeper.Remote

private abbrev Names := Std.HashMap ByteArray (Std.HashSet String)

structure ArchiveIO where
  client : App.Client
  layout : Layout
  mode : Dating
  root : ByteArray
  directories : Array ByteArray
  names : IO.Ref Names

def ArchiveIO.open (client : App.Client) (layout : Layout) (mode : Dating) : IO ArchiveIO := do
  let dirs ← Storage.folders layout
  return ⟨client, layout, mode, Layout.joinParts layout.root, dirs.map (fun d => Layout.joinParts d.parts),
    ← IO.mkRef {}⟩

private def blockedPath (err : IO.Error) : Bool :=
  let raw := Storage.errorBytes err
  let starts (label : String) := raw.extract 0 label.toUTF8.size == label.toUTF8
  Storage.exceptionIs err "FileNotFoundError" || Storage.exceptionIs err "NotADirectoryError" ||
    starts "Refusing destination symlink:" || starts "Destination path escapes the configured root."

private def ArchiveIO.hasName (a : ArchiveIO) (path : ByteArray) : IO Bool := do
  let dir := Storage.parent path
  let cache ← a.names.get
  let names ← match cache[dir]? with
  | some set => pure set
  | none => do
    let mut set := {}
    try
      Storage.checkPath a.root dir
      for entry in ← Storage.entries dir do set := set.insert (← Storage.folded entry.name)
    catch e => unless blockedPath e do throw e
    a.names.modify (·.insert dir set)
    pure set
  return names.contains (← Storage.folded (Storage.name path))

def ArchiveIO.target (a : ArchiveIO) (r : Listed) (file : Option ByteArray) : IO ByteArray := do
  let mut captured := none
  if a.mode == .captureMonth || a.mode == .captureYear then
    if let some path := file then captured := (← Media.read path).capture
  let some p := destination a.layout a.mode r captured | throw (IO.userError "No usable date.")
  return p

def ArchiveIO.find (a : ArchiveIO) (r : Listed) : IO (Option ByteArray) := do
  let some sum := r.checksum | return none
  match lookup r a.mode with
  | .skip => return none
  | .preferred =>
    let (path, same) ← Storage.choose (digest a.client) a.root (← a.target r none) r.size sum
    return if same then some path else none
  | .search =>
    for dir in a.directories do
      let preferred := Storage.join dir r.path
      for candidate in #[preferred, ← Storage.alternate preferred sum.2] do
        if ← a.hasName candidate then
          let size ← try
            Storage.checkPath a.root candidate
            Storage.size candidate (skipNonRegular := true)
          catch e => if blockedPath e then pure none else throw e
          if size != some r.size then continue
          if (← digest a.client candidate sum.1) != sum.2 then continue
          if (← a.target r (some candidate)) == preferred then return some candidate
    return none

def ArchiveIO.publish (a : ArchiveIO) (staging : ByteArray) (r : Listed) (batchFailed : Bool) :
    IO (ByteArray × Bool × Int) := do
  let kind ← IO.ofExcept (verificationKind r batchFailed)
  let staged := Storage.join staging r.path
  Storage.checkPath staging staged
  let size ← IO.ofExcept (verifiedSize r (← Storage.size staged))
  let sum ← IO.ofExcept (verifyDigest r.checksum (← digest a.client staged kind))
  let preferred ← a.target r (some staged)
  let (target, unchanged) ← Storage.choose (digest a.client) a.root preferred size sum
  if unchanged then return (target, true, size)
  Storage.mkdirParents (Storage.parent target)
  Storage.checkPath a.root target
  if let some value := r.modified then setListedMtime staged value
  Storage.sync staged
  let (actual, unchanged) ← Storage.publish (digest a.client) a.root preferred staged size sum
  return (actual, unchanged, size)

end PhotoKeeper.Remote
