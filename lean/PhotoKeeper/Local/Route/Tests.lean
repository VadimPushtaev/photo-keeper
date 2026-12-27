import PhotoKeeper.Local.Route
open PhotoKeeper.Local
example : routeKey ".png" true = some "png" := rfl
example : routeKey ".jpeg" false = some "jpeg_without_camera" := rfl
example : routeKey ".jpeg" true = none := rfl
example : routeKey ".heic" false = none := rfl
example : routeKey ".avi" false = some "video" := rfl
