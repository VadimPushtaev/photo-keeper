import PhotoKeeper.Local.Copy
namespace PhotoKeeper.Local
/-- Each successful, unchanged, or previewed local file contributes to exactly one visible counter. -/
theorem counted_once (c : App.Counts) (organize : Bool) (outcome : Outcome) :
    let n := account c organize outcome
    n.copied + n.sorted + n.unchanged + n.sortUnchanged + n.planned + n.sortPlanned =
      c.copied + c.sorted + c.unchanged + c.sortUnchanged + c.planned + c.sortPlanned + 1 := by
  cases organize <;> cases outcome <;> simp [account] <;> omega
end PhotoKeeper.Local
