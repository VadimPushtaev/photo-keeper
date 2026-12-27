import PhotoKeeper.App.Types

namespace PhotoKeeper.App.Counts

@[simp] theorem failed_add (a b : Counts) : (a.add b).failed = a.failed + b.failed := rfl

end PhotoKeeper.App.Counts
