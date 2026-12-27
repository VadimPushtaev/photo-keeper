import PhotoKeeper.Remote.Listing

open PhotoKeeper.Remote

/-- Standalone timing for the same-size buckets consulted before cleanup. -/
def main (args : List String) : IO Unit := do
  let some count := args.head?.bind String.toNat? | throw (IO.userError "Expected row count")
  let rows : Array Listed := (Array.range count).map fun n =>
    {path := (toString n).toUTF8, folded := toString n, size := 1,
     modified := none, checksum := some ("sha256", toString n)}
  let start ← IO.monoNanosNow
  let presence := Listing.presence [⟨rows⟩]
  let elapsed ← IO.monoNanosNow
  unless (presence.bySize.getD 1 []).length == count do throw (IO.userError "Incomplete index")
  IO.println s!"{count} entries in {elapsed - start} ns"
