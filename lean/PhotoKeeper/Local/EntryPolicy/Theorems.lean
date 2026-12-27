import PhotoKeeper.Local.EntryPolicy.Lemmas
namespace PhotoKeeper.Local

/-- The scanner chooses to descend exactly when the entry is a directory, the step is recursive, and
the entry's name is outside the exclusion list. -/
theorem descent_requires_ownership (r : Bool) (excluded : List ByteArray) (k : String) (n : ByteArray) :
    classify r excluded k n = .descend ↔ k = "directory" ∧ r = true ∧ n ∉ excluded := by
  by_cases dir : k = "directory" <;> by_cases ok : r && !excluded.contains n <;>
    simp_all [classify] <;> split <;> simp_all

/-- The scanner chooses to visit an entry exactly when it is classified as a regular file and its
name passes the internal-file filter. -/
theorem visit_requires_regular_file (r : Bool) (excluded : List ByteArray) (k : String) (n : ByteArray) :
    classify r excluded k n = .visit ↔ k = "file" ∧ skipName n = false := by
  by_cases dir : k = "directory" <;> by_cases file : k = "file" <;>
    simp_all [classify] <;> split <;> simp_all
end PhotoKeeper.Local
