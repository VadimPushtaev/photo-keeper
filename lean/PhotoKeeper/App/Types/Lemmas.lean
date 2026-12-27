import PhotoKeeper.App.Types

namespace PhotoKeeper.App.Counts

/-- Combining two step summaries adds their failure counts together. -/
@[simp] theorem failed_add (a b : Counts) : (a.add b).failed = a.failed + b.failed := rfl

end PhotoKeeper.App.Counts
