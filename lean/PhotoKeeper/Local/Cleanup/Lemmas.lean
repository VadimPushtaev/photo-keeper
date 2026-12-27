import PhotoKeeper.Local.Cleanup
namespace PhotoKeeper.Local
/-- If the file is still present upstream, local cleanup keeps the raw file for every combination of
verification results and dry-run setting. -/
@[simp] theorem upstream_keeps_raw (raw archive dry : Bool) :
    admit (m := Id) true raw archive dry = .keep := rfl
end PhotoKeeper.Local
