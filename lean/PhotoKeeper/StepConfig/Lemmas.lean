import PhotoKeeper.StepConfig

namespace PhotoKeeper.StepConfig

/-- The legacy step kind `sort` normalizes to `organize`. -/
@[simp] theorem normalize_sort : normalizeKind "sort" = "organize" := rfl

/-- Every step kind other than `sort` keeps its original spelling during normalization. -/
theorem normalize_other {kind : String} (h : kind ≠ "sort") :
    normalizeKind kind = kind := by simp [normalizeKind, kindAlias, h]

/-- A step's outputs list starts with its default destination, followed by each route's destination
in route order. -/
theorem outputs_eq (s : StepConfig layout time) :
    s.outputs = s.destination :: s.routes.map Prod.snd := rfl

/-- When a step has a window, file selection uses that window's result. Success returns the filtered
rows and missing count, and a failed comparison propagates. -/
@[simp] theorem select_with_window (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (rows : List α) :
    selectRemoteFiles (some w) cmp stamp rows =
      (w.select cmp stamp rows).map (fun (kept, missing) => .filtered kept missing) := by
  cases h : w.select cmp stamp rows <;> simp [selectRemoteFiles, h]

end PhotoKeeper.StepConfig
