import PhotoKeeper.StepConfig

namespace PhotoKeeper.StepConfig

@[simp] theorem normalize_sort : normalizeKind "sort" = "organize" := rfl

theorem normalize_other {kind : String} (h : kind ≠ "sort") :
    normalizeKind kind = kind := by simp [normalizeKind, kindAlias, h]

theorem outputs_eq (s : StepConfig layout time) :
    s.outputs = s.destination :: s.routes.map Prod.snd := rfl

end PhotoKeeper.StepConfig
