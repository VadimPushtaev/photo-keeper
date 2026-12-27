import PhotoKeeper.App.Workflow

namespace PhotoKeeper.App

@[simp] theorem resolve_previous (s : Step) (previous : List Layout) (h : s.source = .inl "previous") :
    resolve s previous = .inr previous := by simp [resolve, h]

end PhotoKeeper.App
