import PhotoKeeper.Lock.Record

namespace PhotoKeeper.Lock

example : recordMode (.bool true) = some .delete := rfl
example : recordMode (.str "true") = none := rfl
example : recordMode (.num 1) = none := rfl

end PhotoKeeper.Lock
