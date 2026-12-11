import PhotoKeeper.Layout.Folders

namespace PhotoKeeper.Layout

open Template (datePart)

theorem capture_year (dates : Dates) (name : Name) (n : Nat)
    (h : datePart "{year}" name = some n) :
    capture dates "{year}" name = some { dates with year := n } := by
  unfold capture
  rw [h]
  rfl

theorem capture_month (dates : Dates) (name : Name) (n : Nat)
    (h : datePart "{month}" name = some n) :
    capture dates "{month}" name = some { dates with month := n } := by
  unfold capture
  rw [h]
  rfl

end PhotoKeeper.Layout
