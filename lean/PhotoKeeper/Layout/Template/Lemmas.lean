import PhotoKeeper.Layout.Template

namespace PhotoKeeper.Layout.Template

/-- Rendering two lists of template components together gives the same path as rendering each list
with the same year and month and joining the results in order. -/
@[simp] theorem render_append (left right : List Name) (y m : Int) :
    render (left ++ right) y m = render left y m ++ render right y m := by
  simp [render]

/-- Rendering a single component other than `{year}` or `{month}` returns that literal component for
any date. -/
theorem literal_render (part : Name) (y m : Int)
    (hy : part ≠ "{year}") (hm : part ≠ "{month}") :
    render [part] y m = [part] := by
  simp [String.toUTF8] at hy hm
  simp [render, hy, hm]

end PhotoKeeper.Layout.Template
