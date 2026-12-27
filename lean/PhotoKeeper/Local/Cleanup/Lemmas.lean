import PhotoKeeper.Local.Cleanup
namespace PhotoKeeper.Local
@[simp] theorem upstream_keeps_raw (raw archive dry : Bool) :
    admit (m := Id) true raw archive dry = .keep := rfl
end PhotoKeeper.Local
