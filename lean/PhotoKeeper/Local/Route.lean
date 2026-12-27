import PhotoKeeper.App.Types
import PhotoKeeper.Storage.Publish
import PhotoKeeper.Media.Read

namespace PhotoKeeper.Local
open App

def videoExtensions := [".mov", ".mp4", ".m4v", ".avi", ".mkv", ".webm", ".mts", ".m2ts", ".3gp", ".mpg", ".mpeg"]

def inspectCamera (ext : String) (routes : List (String × Layout)) : Bool :=
  (ext == ".jpg" || ext == ".jpeg") && (routes.lookup "jpeg_without_camera").isSome

def inspectDate (step : Step) : Bool := step.date_source == "capture" && step.outputs.any (!·.fields.isEmpty)

def routeKey (ext : String) (hasCamera : Bool) : Option String :=
  if videoExtensions.contains ext then some "video"
  else if ext == ".png" then some "png"
  else if (ext == ".jpg" || ext == ".jpeg") && !hasCamera then some "jpeg_without_camera"
  else none

def selectOutput (step : Step) (ext : String) (camera : Bool) : Layout :=
  ((routeKey ext camera).bind (fun k => step.routes.lookup k)).getD step.destination

end PhotoKeeper.Local
