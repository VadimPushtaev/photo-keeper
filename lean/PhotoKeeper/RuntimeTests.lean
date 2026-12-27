import PhotoKeeper.App.Workflow.RuntimeTests
import PhotoKeeper.Layout.Folders.RuntimeTests
import PhotoKeeper.Local.Traversal.RuntimeTests

def main : IO Unit := do
  PhotoKeeper.Layout.testFolders
  PhotoKeeper.Local.testTraversal
  PhotoKeeper.App.checkWorkflow
