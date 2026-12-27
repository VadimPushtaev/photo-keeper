import PhotoKeeper.Layout

namespace PhotoKeeper.Layout

/-- A layout constructed with an explicit base uses that base as its root for any list of
components. -/
theorem root_with_base (ps : List Overlap.Component) (base : List Name) :
    (PhotoKeeper.Layout.mk ps (some base)).root = base := rfl

/-- Building a layout from two lists of components joined together gives the original names from the
first list followed by those from the second. -/
theorem parts_append (a b : List Overlap.Component) (base : Option (List Name)) :
    (PhotoKeeper.Layout.mk (a ++ b) base).parts = a.map Prod.fst ++ b.map Prod.fst := by
  simp [parts]

end PhotoKeeper.Layout
