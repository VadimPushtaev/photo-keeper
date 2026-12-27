import PhotoKeeper.Bindings.Step.Selection
open PhotoKeeper.Bindings

example : listingTime (10, 0, none) = (10, 1, some 0) := rfl
example : compareHostTime (12, 1, some 2) (10, 2, some 0) = some .eq := rfl
