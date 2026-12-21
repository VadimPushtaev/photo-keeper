import PhotoKeeper.Bindings.Paths

namespace PhotoKeeper.Bindings

example : recordMode (.bool true) = some .delete := rfl
example : recordMode (.str "true") = none := rfl
example : recordMode (.num 1) = none := rfl

end PhotoKeeper.Bindings
