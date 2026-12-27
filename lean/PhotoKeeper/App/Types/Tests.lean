import PhotoKeeper.App.Types

open PhotoKeeper.App

example : ({copied := 1, failed := 1} : Counts).add {rawDeleted := 2} =
    {copied := 1, failed := 1, rawDeleted := 2} := rfl
