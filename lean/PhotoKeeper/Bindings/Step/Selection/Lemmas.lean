import PhotoKeeper.Bindings.Step.Selection
import PhotoKeeper.StepConfig.Lemmas

namespace PhotoKeeper.Bindings

/-- With explicit bounds, successful selection always supplies a list of positions,
including when the filtered listing is empty. -/
theorem selectIndices_with_window (w : ModifiedWindow HostTime) (stamps : List (Option HostTime)) :
    selectIndices (some w) stamps =
      (w.select compareHostTime (fun row => row.1.map listingTime) stamps.zipIdx).map
        (fun (rows, missing) => (some (rows.map Prod.snd), missing)) := by
  cases h : w.select compareHostTime (fun row => row.1.map listingTime) stamps.zipIdx with
  | none => simp [selectIndices, h]
  | some result =>
    obtain ⟨_, _⟩ := result
    simp [selectIndices, h]

end PhotoKeeper.Bindings
