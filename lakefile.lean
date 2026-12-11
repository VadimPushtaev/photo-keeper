import Lake
open Lake DSL

package PhotoKeeper where
  srcDir := "lean"

@[default_target] lean_lib PhotoKeeper
@[default_target] lean_lib LayoutChecks

@[test_driver] lean_exe folderRuntimeTests where
  root := `PhotoKeeper.Layout.Folders.RuntimeTests
