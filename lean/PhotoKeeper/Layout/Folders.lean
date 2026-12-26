import PhotoKeeper.Layout.Directory

namespace PhotoKeeper.Layout

open Template (fieldNames datePart)

structure Dates where
  year : Option Nat := none
  month : Option Nat := none
  deriving DecidableEq, Repr

def capture (dates : Dates) (field name : Name) : Option Dates := do
  let value ← datePart field name
  return if field == "{year}" then { dates with year := value }
         else { dates with month := value }

structure Folder where
  parts : List Name
  year : Option Nat := none
  month : Option Nat := none
  deriving BEq

def entryDates (parent field : Name) (dates : Dates)
    (entry : DirectoryEntry) : Except WalkError (Option Dates) := do
  let some updated := capture dates field entry.1 | return none
  if let some number := entry.2 then throw (.os number (joinPart parent entry.1))
  else return some updated

/-- Scan only as deep as the remaining template. Both recursive calls consume one component. -/
def collectFolders (fs : FileSystem) (root : List Name) :
    List Name → List Name → Dates → Array Folder → Disk (Array Folder)
  | [], relative, dates, found => do
    let path := relative.foldl joinPart (joinParts root)
    if (← fs.kind path) = .directory then return found.push ⟨root ++ relative, dates.year, dates.month⟩
    return found
  | part :: rest, relative, dates, found => do
    fs.interrupt
    let path := relative.foldl joinPart (joinParts root)
    if fieldNames.contains part then
      checkPath fs (joinParts root) relative
      let entries ← fs.entries path (Template.entryPattern part)
      entries.foldlM (init := found) fun result entry => do
        fs.interrupt
        let some updated ← ofExcept (entryDates path part dates entry) | return result
        collectFolders fs root rest (relative ++ [entry.1]) updated result
    else if escapingPart part then throw .escape
    else if (← fs.kind (joinPart path part)) = .directory then
      collectFolders fs root rest (relative ++ [part]) dates found
    else return found

def folders (layout : Layout) (fs : FileSystem) : Disk (Array Folder) := do
  let root := layout.root
  match root with
  | anchor :: rest => if isAnchor anchor then checkPath fs anchor rest else checkPath fs "" root
  | [] => pure ()
  let some relative := relativeParts layout.parts root | throw .baseMismatch
  collectFolders fs root relative [] {} #[]

end PhotoKeeper.Layout
