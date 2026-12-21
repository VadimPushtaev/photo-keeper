import PhotoKeeper.Layout

namespace PhotoKeeper.Paths

inductive AccessMode where
  | read | publish | delete
  deriving DecidableEq

structure PathAccess where
  layout : Layout
  mode : AccessMode

def AccessMode.conflicts (a b : AccessMode) : Bool := a != b || a == .delete

def isAbsolute (layout : Layout) : Bool :=
  layout.components.head?.any fun p => Layout.isAnchor p.1

/-- Relative paths identify rclone remotes. Their braces are literal and their
case-folded components use ordinary ancestor matching. -/
def pathsOverlap (a b : Layout) : Bool :=
  match isAbsolute a, isAbsolute b with
  | true, true => a.overlaps b
  | false, false =>
    let left := a.components.map Prod.snd
    let right := b.components.map Prod.snd
    left.isPrefixOf right || right.isPrefixOf left
  | _, _ => false

def PathAccess.conflicts (a b : PathAccess) : Bool :=
  a.mode.conflicts b.mode && pathsOverlap a.layout b.layout

/-- Return the first conflicting path in the proposed run, for the operator's error message. -/
def firstConflict (proposed active : List PathAccess) : Option PathAccess :=
  proposed.find? fun a => active.any a.conflicts

end PhotoKeeper.Paths
