import PhotoKeeper.Local.EntryPolicy.Lemmas
namespace PhotoKeeper.Local

/-- A walk only descends into directories it owns, and only for a recursive step. -/
theorem descent_requires_ownership (r : Bool) (excluded : List ByteArray) (k : String) (n : ByteArray) :
    classify r excluded k n = .descend ↔ k = "directory" ∧ r = true ∧ n ∉ excluded := by
  by_cases dir : k = "directory" <;> by_cases ok : r && !excluded.contains n <;>
    simp_all [classify] <;> split <;> simp_all

/-- Every delivered file is a regular non-internal entry. Symlinks and special files are skipped. -/
theorem visit_requires_regular_file (r : Bool) (excluded : List ByteArray) (k : String) (n : ByteArray) :
    classify r excluded k n = .visit ↔ k = "file" ∧ skipName n = false := by
  by_cases dir : k = "directory" <;> by_cases file : k = "file" <;>
    simp_all [classify] <;> split <;> simp_all
end PhotoKeeper.Local
