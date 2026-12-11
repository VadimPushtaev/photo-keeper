import PhotoKeeper.Layout.Template

namespace PhotoKeeper.Layout.Overlap

open Template

/-- Pair the original component with its Unicode case fold supplied by the host. -/
abbrev Component := Name × Name

def compatible (a b : Component) : Bool :=
  a.2 == b.2 || ((a.2 == "/" || a.2 == "//") && (b.2 == "/" || b.2 == "//")) ||
  (datePart a.1 b.1).isSome || (datePart b.1 a.1).isSome

def overlaps : List Component → List Component → Bool
  | a :: as, b :: bs => compatible a b && overlaps as bs
  | _, _ => true

end PhotoKeeper.Layout.Overlap
