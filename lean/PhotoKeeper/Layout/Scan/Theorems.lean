import PhotoKeeper.Layout.Scan.Lemmas

namespace PhotoKeeper.Layout

/-- A new nested route gets its own walk and the enclosing walk must skip its entrance. -/
theorem nested_root_scheduled_and_excluded (plan : ScanPlan) (source : Name)
    (parent : List Name) (name : Name) (year month : Option Nat)
    (h : plan.slots[parent ++ [name]]? = none) :
    let folder : Folder := ⟨parent ++ [name], year, month⟩
    let next := plan.add source folder
    next.roots = plan.roots.push (source, folder) ∧ name ∈ next.excluded parent := by
  dsimp only
  constructor
  · simp [ScanPlan.add, h]
  · simp [excluded_after_new_child, h]

/-- Further discoveries cannot make a parent walk re-enter a nested route. -/
theorem later_layout_preserves_exclusion (plan : ScanPlan) (source : Name) (folders : Array Folder)
    (parent : List Name) (child : Name) (h : child ∈ plan.excluded parent) :
    child ∈ (plan.addFolders source folders).excluded parent := by
  exact Array.foldl_induction (fun _ p => child ∈ ScanPlan.excluded p parent) h
    (fun _ _ ih => add_preserves_exclusion _ source _ parent child ih)

/-- The last layout matching a directory owns its original position in discovery order. -/
theorem duplicate_replaces_owner (plan : ScanPlan) (source : Name) (slot : Nat) (folder : Folder)
    (h : plan.slots[folder.parts]? = some slot) (valid : slot < plan.roots.size) :
    let next := plan.add source folder
    next.roots.size = plan.roots.size ∧ next.roots[slot]? = some (source, folder) ∧
      next.exclusions = plan.exclusions := by
  simp [ScanPlan.add, h, Array.setIfInBounds, valid]

/-- The selected root and an accepted relative directory reconstruct the walked path. -/
theorem relative_directory_reconstructs_path (folder : Folder) (directory below : List Name)
    (h : folder.relativeDirectory directory = some below) :
    folder.parts ++ below = directory := by
  unfold Folder.relativeDirectory relativeParts at h
  split at h
  next ok =>
    rw [← Option.some.inj h]
    exact List.prefix_iff_eq_append.mp (List.isPrefixOf_iff_prefix.mp (Bool.and_eq_true_iff.mp ok).2)
  next => contradiction

theorem folder_year_uses_fallback_month (parts : List Name) (y : Nat) (output : Layout)
    (year month : Int) :
    (Folder.mk parts (some y) none).renderDestination output year month = output.render y month := rfl

theorem folder_month_uses_fallback_year (parts : List Name) (m : Nat) (output : Layout)
    (year month : Int) :
    (Folder.mk parts none (some m)).renderDestination output year month = output.render year m := rfl

end PhotoKeeper.Layout
