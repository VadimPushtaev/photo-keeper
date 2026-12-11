import PhotoKeeper.Layout

namespace PhotoKeeper.Layout

theorem root_with_base (ps : List Overlap.Component) (base : List Name) :
    (PhotoKeeper.Layout.mk ps (some base)).root = base := rfl

theorem parts_append (a b : List Overlap.Component) (base : Option (List Name)) :
    (PhotoKeeper.Layout.mk (a ++ b) base).parts = a.map Prod.fst ++ b.map Prod.fst := by
  simp [parts]

end PhotoKeeper.Layout
