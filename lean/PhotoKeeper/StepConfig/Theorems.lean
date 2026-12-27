import PhotoKeeper.ModifiedWindow.Lemmas
import PhotoKeeper.StepConfig.Lemmas

namespace PhotoKeeper.StepConfig

/-- Normalizing a step kind twice gives the same spelling as normalizing it once. -/
theorem normalize_idempotent (kind : String) : normalizeKind (normalizeKind kind) = normalizeKind kind := by
  by_cases h : kind = "sort"
  · subst kind; rfl
  · simp [normalize_other h]

/-- A step has one output for its default destination plus one output for each route. -/
theorem outputs_length (s : StepConfig layout time) : s.outputs.length = s.routes.length + 1 := by
  simp [outputs_eq]

/-- The output one position after a route's index is that route's destination. If the route index is
out of bounds, that output position is also out of bounds. -/
theorem output_at_route (s : StepConfig layout time) (i : Nat) :
    s.outputs[i + 1]? = s.routes[i]?.map Prod.snd := by simp [outputs_eq, List.getElem?_map]

/-- A step without a modification window selects its entire remote listing for any rows and
timestamp comparison. -/
theorem unrestricted_keeps_entire_listing (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (rows : List α) :
    selectRemoteFiles none cmp stamp rows = some .all := rfl

/-- If a step returns a filtered listing, it contains exactly the input rows whose timestamps fall
inside the window, in order with duplicates preserved. Its missing count equals the number of input
rows without timestamps. -/
theorem filtered_listing_contract (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (rows kept : List α) (missing : Nat)
    (ok : selectRemoteFiles (some w) cmp stamp rows = some (.filtered kept missing)) :
    kept = rows.filter (fun r => ((stamp r).bind (w.includes cmp)).getD false) ∧
    missing = rows.countP (fun r => (stamp r).isNone) := by
  cases h : w.select cmp stamp rows with
  | none => simp [h] at ok
  | some p =>
    obtain ⟨xs, n⟩ := p
    obtain ⟨rfl, rfl⟩ : xs = kept ∧ n = missing := by simpa [h] using ok
    simpa using ModifiedWindow.collect_result w cmp stamp rows [] 0 xs n h

end PhotoKeeper.StepConfig
