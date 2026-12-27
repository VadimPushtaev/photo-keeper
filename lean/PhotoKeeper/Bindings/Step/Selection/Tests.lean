import PhotoKeeper.Bindings.Step.Selection
open PhotoKeeper.Bindings

example : listingTime (10, 0, none) = (10, 1, some 0) := rfl
example : compareHostTime (12, 1, some 2) (10, 2, some 0) = some .eq := rfl

-- Two readings of a repeated local time compare by wall time when the host reports the same zone.
example : compareHostTime (1000, 3, some 60) (1000, 3, some 120) = some .eq := rfl
example : compareHostTime (1000, 3, none) (1000, 4, some 0) = none := rfl
example : compareHostTime (315537983999999998, 1, some 0) (315537983999999999, 1, some 0)
    = some .lt := rfl
