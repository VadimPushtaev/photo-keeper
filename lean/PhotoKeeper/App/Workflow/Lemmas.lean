import PhotoKeeper.App.Workflow

namespace PhotoKeeper.App

/-- If a step names `previous` as its source, it reads the entire list of layouts supplied by the
previous step, in order. -/
@[simp] theorem resolve_previous (s : Step) (previous : List Layout) (h : s.source = .inl "previous") :
    resolve s previous = .inr previous := by simp [resolve, h]

end PhotoKeeper.App
