import PhotoKeeper.Layout.Overlap

namespace PhotoKeeper

/-- A folder template and its optional base. The connector supplies the Unicode
case-folded components once, using the same Unicode version as the Python caller. -/
structure Layout where
  components : List Layout.Overlap.Component
  base : Option (List Layout.Name) := none

namespace Layout

def parts (layout : Layout) := layout.components.map Prod.fst

def fields (layout : Layout) := Template.fields layout.parts

def render (layout : Layout) (year month : Int) := Template.render layout.parts year month

def overlaps (a b : Layout) := Overlap.overlaps a.components b.components

def isAnchor (s : Name) : Bool := s == "/" || s == "//"

def root (layout : Layout) : List Name :=
  let parent := match layout.parts with
    | [p] => if isAnchor p then [p] else []
    | ps => ps.dropLast
  Template.root layout.parts parent layout.base

/-- The empty relative base "." is not a prefix of an absolute filesystem path. -/
def relativeParts (parts base : List Name) : Option (List Name) :=
  if parts.head?.filter isAnchor == base.head?.filter isAnchor && base.isPrefixOf parts then
    some (parts.drop base.length)
  else none

def joinPart (path part : Name) : Name :=
  if path.isEmpty || isAnchor path then path ++ part else path ++ "/".toUTF8 ++ part

def joinParts (parts : List Name) : Name :=
  let path := parts.foldl joinPart ""
  if path.isEmpty then "." else path

end PhotoKeeper.Layout
