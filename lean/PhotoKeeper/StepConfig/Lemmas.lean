import PhotoKeeper.StepConfig

namespace PhotoKeeper.StepConfig

@[simp] theorem normalize_sort : normalizeKind "sort" = "organize" := rfl

theorem normalize_other {kind : String} (h : kind ≠ "sort") :
    normalizeKind kind = kind := by simp [normalizeKind, kindAlias, h]

theorem outputs_eq (s : StepConfig layout time) :
    s.outputs = s.destination :: s.routes.map Prod.snd := rfl

@[simp] theorem select_with_window (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (rows : List α) :
    selectRemoteFiles (some w) cmp stamp rows =
      (w.select cmp stamp rows).map (fun (kept, missing) => .filtered kept missing) := by
  cases h : w.select cmp stamp rows <;> simp [selectRemoteFiles, h]

end PhotoKeeper.StepConfig
