import PhotoKeeper.Layout.Folders

namespace PhotoKeeper.Layout

open Template (datePart)

/-- When a directory name parses as a year, capturing it sets the year to that value and preserves
the previously recorded month. -/
theorem capture_year (dates : Dates) (name : Name) (n : Nat)
    (h : datePart "{year}" name = some n) :
    capture dates "{year}" name = some { dates with year := n } := by
  unfold capture
  rw [h]
  rfl

/-- When a directory name parses as a month, capturing it sets the month to that value and preserves
the previously recorded year. -/
theorem capture_month (dates : Dates) (name : Name) (n : Nat)
    (h : datePart "{month}" name = some n) :
    capture dates "{month}" name = some { dates with month := n } := by
  unfold capture
  rw [h]
  rfl

end PhotoKeeper.Layout
