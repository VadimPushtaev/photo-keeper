import PhotoKeeper.Remote.Presence

namespace PhotoKeeper.Remote

/-- After reading a checksum for one algorithm, looking up any algorithm still gives the same digest
as before when cache misses are filled by the same digest function. -/
theorem cached_read_preserves_digest (known : List Checksum) (digest : String → String)
    (kind other : String) :
    (((readSum (m := Id) digest known kind).2.lookup other).getD (digest other)) =
      (known.lookup other).getD (digest other) := by
  cases h : known.lookup kind with
  | some value => simp [readSum, h, pure]
  | none =>
    by_cases same : kind = other
    · subst other; simp [readSum, h, bind, pure]
    · have distinct : (other == kind) = false := by simpa using Ne.symm same
      simp [readSum, h, bind, pure, List.lookup_cons, distinct]

/-- If the upstream checksum search reports no match, every row has a checksum and its expected
digest differs from the cached or computed digest for that row's algorithm. -/
theorem matches_false_requires_different_content (known : List Checksum) (digest : String → String)
    (rows : List (Option Checksum)) (absent : matchesUpstream (m := Id) digest known rows = false) :
    ∀ row ∈ rows, ∃ kind expected, row = some (kind, expected) ∧
      (known.lookup kind).getD (digest kind) ≠ expected := by
  induction rows generalizing known with
  | nil => simp
  | cons row rest ih =>
    cases row with
    | none => contradiction
    | some pair =>
      obtain ⟨kind, expected⟩ := pair
      let read := readSum (m := Id) digest known kind
      have step : (if read.1 == expected then true else matchesUpstream (m := Id) digest read.2 rest) = false := absent
      split at step
      · contradiction
      · rename_i different
        intro row member
        rcases List.mem_cons.mp member with rfl | later
        · refine ⟨kind, expected, rfl, ?_⟩
          cases h : known.lookup kind <;> simpa [read, readSum, h, pure, bind] using different
        · obtain ⟨k, v, eq, ne⟩ := ih read.2 step row later
          exact ⟨k, v, eq, by simpa [read, cached_read_preserves_digest] using ne⟩

end PhotoKeeper.Remote
