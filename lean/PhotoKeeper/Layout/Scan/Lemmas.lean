import PhotoKeeper.Layout.Scan
import Std.Data.HashMap.Lemmas

namespace PhotoKeeper.Layout

/-- Adding a child folder that has no scan slot puts its name at the front of the parent's existing
list of children to skip. -/
theorem excluded_after_new_child (plan : ScanPlan) (source : Name)
    (parent : List Name) (name : Name) (year month : Option Nat)
    (h : plan.slots[parent ++ [name]]? = none) :
    (plan.add source ⟨parent ++ [name], year, month⟩).excluded parent =
      name :: plan.excluded parent := by
  simp [ScanPlan.add, ScanPlan.excluded, h]

/-- A child already marked to be skipped when scanning its parent is still marked after adding any
one folder to the scan plan. -/
theorem add_preserves_exclusion (plan : ScanPlan) (source : Name) (folder : Folder)
    (parent : List Name) (child : Name) (h : child ∈ plan.excluded parent) :
    child ∈ (plan.add source folder).excluded parent := by
  cases registered : plan.slots[folder.parts]? with
  | some slot => simpa [ScanPlan.add, registered, ScanPlan.excluded] using h
  | none =>
    cases last : folder.parts.getLast? with
    | none => simpa [ScanPlan.add, registered, last, ScanPlan.excluded] using h
    | some name =>
      by_cases same : folder.parts.dropLast = parent
      · simp [ScanPlan.add, registered, last, ScanPlan.excluded, same]
        exact Or.inr h
      · simpa [ScanPlan.add, registered, last, ScanPlan.excluded, Std.HashMap.getD_insert, same] using h

/-- Appending components to a folder path and asking for the result relative to that folder returns
exactly those components, provided the path anchor stays the same. -/
theorem relativeDirectory_append (folder : Folder) (below : List Name)
    (anchor : (folder.parts ++ below).head?.filter isAnchor = folder.parts.head?.filter isAnchor) :
    folder.relativeDirectory (folder.parts ++ below) = some below := by
  unfold Folder.relativeDirectory relativeParts
  rw [anchor]
  simp

end PhotoKeeper.Layout
