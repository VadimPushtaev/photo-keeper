import PhotoKeeper.Layout.Folders
import Std.Data.HashMap

namespace PhotoKeeper.Layout

/-- A scan shares one plan across all source layouts in the step. -/
structure ScanPlan where
  /-- In walk order, the owning layout’s safety root and the matched directory. -/
  roots : Array (Name × Folder) := #[]
  slots : Std.HashMap (List Name) Nat := {}
  /-- Immediate child names where a walk must give way to a separately scheduled root. -/
  exclusions : Std.HashMap (List Name) (List Name) := {}

def ScanPlan.add (plan : ScanPlan) (source : Name) (folder : Folder) : ScanPlan :=
  let key := folder.parts
  match plan.slots[key]? with
  | some slot => { plan with roots := plan.roots.setIfInBounds slot (source, folder) }
  | none =>
    let exclusions := match key.getLast? with
      | none => plan.exclusions
      | some name => plan.exclusions.insert key.dropLast
          (name :: plan.exclusions.getD key.dropLast [])
    { roots := plan.roots.push (source, folder), slots := plan.slots.insert key plan.roots.size,
      exclusions }

def ScanPlan.addFolders (plan : ScanPlan) (source : Name) (folders : Array Folder) : ScanPlan :=
  folders.foldl (fun p f => p.add source f) plan

def ScanPlan.excluded (plan : ScanPlan) (directory : List Name) : List Name :=
  plan.exclusions.getD directory []

/-- The walker supplies a directory beneath this matched root. -/
def Folder.relativeDirectory (folder : Folder) (directory : List Name) : List Name :=
  directory.drop folder.parts.length

def Folder.renderDestination (folder : Folder) (output : Layout) (year month : Int) : List Name :=
  output.render (folder.year.map Int.ofNat |>.getD year) (folder.month.map Int.ofNat |>.getD month)

end PhotoKeeper.Layout
