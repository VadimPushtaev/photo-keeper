import PhotoKeeper.Paths.Access

namespace PhotoKeeper.Paths
open scoped Layout

private def remote (name : Layout.Name) : Layout := ⟨[("cloud:", "cloud:"), (name, name)], none⟩

example : (PathAccess.mk (remote "{year}") .delete).conflicts ⟨remote "2024", .read⟩ = false := by decide
example : (PathAccess.mk (remote "in") .publish).conflicts ⟨remote "in", .read⟩ = true := by decide

end PhotoKeeper.Paths
