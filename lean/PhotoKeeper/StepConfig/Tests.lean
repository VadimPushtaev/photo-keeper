import PhotoKeeper.StepConfig

open PhotoKeeper

private def exampleStep : StepConfig Nat Int :=
  { kind := "organize", source := .inl "previous", destination := 10,
    routes := [("png", 3), ("video", 10), ("png", 3)] }

example : exampleStep.outputs = [10, 3, 10, 3] := rfl
example : StepConfig.normalizeKind "sort" = "organize" := rfl
example : exampleStep.window = none ∧ exampleStep.recursive = true := by decide
