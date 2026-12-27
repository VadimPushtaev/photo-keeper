import PhotoKeeper.StepConfig
import PhotoKeeper.Bindings.Step.Selection

namespace PhotoKeeper.App

abbrev Step := StepConfig Layout Bindings.HostTime

structure Chain where
  name : String
  enabled : Bool
  steps : List Step

structure Inventory where
  chains : List Chain
  rcloneConfig : Option ByteArray := none

structure Client where
  config : Option ByteArray := none
  rate : Option String := none

structure Counts where
  copied : Nat := 0
  unchanged : Nat := 0
  planned : Nat := 0
  sorted : Nat := 0
  sortUnchanged : Nat := 0
  sortPlanned : Nat := 0
  sourceDeleted : Nat := 0
  rawDeleted : Nat := 0
  sourceDeletePlanned : Nat := 0
  rawDeletePlanned : Nat := 0
  failed : Nat := 0
  deriving Inhabited, DecidableEq, Repr

def Counts.add (a b : Counts) : Counts where
  copied := a.copied + b.copied
  unchanged := a.unchanged + b.unchanged
  planned := a.planned + b.planned
  sorted := a.sorted + b.sorted
  sortUnchanged := a.sortUnchanged + b.sortUnchanged
  sortPlanned := a.sortPlanned + b.sortPlanned
  sourceDeleted := a.sourceDeleted + b.sourceDeleted
  rawDeleted := a.rawDeleted + b.rawDeleted
  sourceDeletePlanned := a.sourceDeletePlanned + b.sourceDeletePlanned
  rawDeletePlanned := a.rawDeletePlanned + b.rawDeletePlanned
  failed := a.failed + b.failed

end PhotoKeeper.App
