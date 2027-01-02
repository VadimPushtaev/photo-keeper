import PhotoKeeper.Remote.Staging

namespace PhotoKeeper.Remote.Staging

/-- Every cleanup candidate is a successfully inspected regular registry file
whose name begins with the staging prefix. -/
theorem candidate_requires_staging_file (e : Storage.Entry) (h : candidate e = true) :
    e.errno = 0 ∧ e.kind = "file" ∧
    ∃ name, String.fromUTF8? e.name = some name ∧ name.startsWith stagePrefix = true := by
  cases he : String.fromUTF8? e.name <;> simp [candidate, he, and_assoc] at h ⊢
  exact h

/-- Given the host observations, cleanup approves exactly the batches it could lock that are at
least a day old whose recorded path and inode match an observed directory. -/
theorem mayRemove_iff (now modified : Int) (locked : Bool) (record path : String)
    (inode : Option String) :
    mayRemove (m := Id) now locked modified record path inode = true ↔
      locked = true ∧ modified + dayNs ≤ now ∧
      ∃ ino, inode = some ino ∧ record = identity path ino := by
  cases locked <;> cases inode <;> simp [mayRemove, bind, pure]
  rename_i ino
  split
  · simp [show ¬ modified + dayNs ≤ now by omega]
  · have old : modified + dayNs ≤ now := by omega
    simp only [old, true_and]
    split
    · exact beq_iff_eq
    · rename_i mismatch
      constructor
      · intro h; contradiction
      · intro eq
        exact False.elim (mismatch ⟨ino.toList, by simp [eq, identity]⟩)

/-- If the exclusive lock is unavailable, the decision returns immediately
without executing any metadata, record or directory lookup. -/
theorem busy_skips_reads [Monad m] (now : Int) (modified : m Int) (record : m String)
    (path : String) (inode : m (Option String)) :
    mayRemove now false modified record path inode = pure false := by
  simp [mayRemove]

end PhotoKeeper.Remote.Staging
