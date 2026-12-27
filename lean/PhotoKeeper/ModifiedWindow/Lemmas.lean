import PhotoKeeper.ModifiedWindow

namespace PhotoKeeper.ModifiedWindow

/-- If collection succeeds, the result starts with the previously kept rows in reverse accumulator
order, followed by the remaining rows whose timestamps fall inside the window, in input order. Each
remaining row without a timestamp adds one to the starting missing count. -/
theorem collect_result (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (rows acc : List α) (n : Nat) (kept : List α) (missing : Nat)
    (ok : w.collect cmp stamp rows acc n = some (kept, missing)) :
    kept = acc.reverse ++ rows.filter (fun r => ((stamp r).bind (w.includes cmp)).getD false) ∧
    missing = n + rows.countP (fun r => (stamp r).isNone) := by
  induction rows generalizing acc n with
  | nil => simpa [collect, eq_comm] using ok
  | cons r rs ih =>
    cases ht : stamp r with
    | none =>
      simpa [ht, List.countP_cons, Nat.add_assoc, Nat.add_comm, Nat.add_left_comm] using
        ih acc (n + 1) (by simpa [collect, ht] using ok)
    | some t =>
      cases hi : w.includes cmp t with
      | none => simp [collect, ht, hi] at ok
      | some b =>
        cases b with
        | false =>
          simpa [ht, hi, List.countP_cons] using ih acc n (by simpa [collect, ht, hi] using ok)
        | true =>
          simpa [ht, hi, List.countP_cons, List.append_assoc] using
            ih (r :: acc) n (by simpa [collect, ht, hi] using ok)

/-- If window membership can be decided for every timestamp, collection returns a result for any
rows, previously kept rows, and starting missing count. -/
theorem collect_defined (w : ModifiedWindow τ) (cmp : τ → τ → Option Ordering)
    (stamp : α → Option τ) (total : ∀ t, (w.includes cmp t).isSome)
    (rows acc : List α) (n : Nat) : (w.collect cmp stamp rows acc n).isSome := by
  induction rows generalizing acc n with
  | nil => rfl
  | cons r rs ih =>
    cases ht : stamp r with
    | none => simpa [collect, ht] using ih acc (n + 1)
    | some t =>
      cases hi : w.includes cmp t with
      | none => simpa [hi] using total t
      | some b =>
        cases b with
        | false => simpa [collect, ht, hi] using ih acc n
        | true => simpa [collect, ht, hi] using ih (r :: acc) n

end PhotoKeeper.ModifiedWindow
