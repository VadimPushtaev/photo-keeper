import PhotoKeeper.Remote.Listing
open PhotoKeeper PhotoKeeper.Remote PhotoKeeper.Bindings

private def window : ModifiedWindow HostTime := ⟨(10, 1, some 0), (12, 1, some 0)⟩
private def entry (time : Option HostTime) : Listed :=
  ⟨⟨"img".toUTF8, 1, time.map (fun t => ⟨t, 2025, 1, ""⟩), none⟩, "img"⟩
private def listing : Listing :=
  ⟨#[entry none, entry (some (10, 0, none)), entry (some (12, 1, some 0))]⟩

example : (listing.select none).map (fun (rows, n) => (rows.size, n)) = some (3, 0) := rfl
example : (listing.select (some window)).map (fun (rows, n) => (rows.size, n)) = some (1, 1) := by decide
