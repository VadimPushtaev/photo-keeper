import PhotoKeeper.Layout

namespace PhotoKeeper.Layout

inductive WalkError where
  | os (number : Nat) (path : Name)
  | symlink (path : Name)
  | escape
  | baseMismatch
  | host

abbrev Disk := EIO WalkError

inductive FileKind where
  | other | directory | symlink
  deriving DecidableEq

/-- A possible directory and any errno encountered while checking its type. -/
abbrev DirectoryEntry := Name × Option Nat

structure FileSystem where
  kind : Name → Disk FileKind
  entries : Name → String → Disk (Array DirectoryEntry)
  interrupt : Disk Unit := pure ()

def escapingPart (part : Name) : Bool := part == "." || part == ".."

def checkPath (fs : FileSystem) (start : Name) : List Name → Disk Unit
  | [] => pure ()
  | part :: rest => do
    if escapingPart part then throw .escape
    else
      let path := joinPart start part
      if (← fs.kind path) = .symlink then throw (.symlink path)
      else checkPath fs path rest

end PhotoKeeper.Layout
