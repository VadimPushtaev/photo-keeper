import PhotoKeeper.Layout.Folders

open PhotoKeeper.Layout

private def fixture : FileSystem where
  kind _ := pure .directory
  entries path pattern :=
    if path == "photos" && pattern == "[0-9]{4}" then pure #[("2025", none), ("2024", none)]
    else if path == "photos/2025" && pattern == "[0-9]{2}" then pure #[("02", none), ("13", none)]
    else if path == "photos/2024" && pattern == "[0-9]{2}" then pure #[("12", none)]
    else throw .host

def main : IO Unit := do
  let layout : PhotoKeeper.Layout := ⟨[("photos", "photos"), ("{year}", "{year}"),
    ("{month}", "{month}")], none⟩
  let .ok rows ← (folders layout fixture).toBaseIO | throw <| IO.userError "walk failed"
  let expected : Array (Name × Dates) := #[("photos/2025/02", ⟨some 2025, some 2⟩),
    ("photos/2024/12", ⟨some 2024, some 12⟩)]
  unless rows.map (fun f => (f.path, f.dates)) == expected do
    throw <| IO.userError "expected exactly both matching folders in discovery order"
  let .ok #[] ← (folders layout { fixture with entries := fun _ _ => pure #[] }).toBaseIO
    | throw <| IO.userError "an empty directory should produce an empty collection"
  let .error .host ← (folders layout { fixture with interrupt := throw .host }).toBaseIO
    | throw <| IO.userError "an interrupted walk should propagate the error"
