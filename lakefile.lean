import Lake
open Lake DSL

package PhotoKeeper where
  srcDir := "lean"

@[default_target] lean_lib PhotoKeeper
