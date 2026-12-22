import PhotoKeeper.Paths.Plan

namespace PhotoKeeper.Paths
open scoped Layout

private def localPath (name : Layout.Name) : Layout := ⟨[("/", "/"), (name, name)], none⟩

example : firstOverlap [⟨none, [localPath "{year}", localPath "2024"], false⟩] [] 1 = none := by decide
example : firstOverlap [⟨none, [localPath "{year}"], false⟩, ⟨none, [localPath "2024"], false⟩]
    [] 1 = some 2 := by cbv

example : firstOverlap [
    ⟨some (localPath "incoming"), [localPath "raw"], false⟩,
    ⟨none, [localPath "album"], false⟩,
    ⟨none, [localPath "incoming"], false⟩,
    ⟨none, [localPath "raw"], false⟩] [] 1 = some 3 := by cbv

end PhotoKeeper.Paths
