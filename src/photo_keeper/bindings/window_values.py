"""Frozen Python projections and the native operations on their fields."""

import json
from datetime import datetime

from photo_keeper.bindings.library import library
from photo_keeper.bindings.records import keyword_record

WindowFields = keyword_record(
    "ModifiedWindow",
    module="photo_keeper.config.modified_window",
    types={"modified_from": datetime, "modified_before": datetime},
)
WindowBounds = library.value_class("make_window_bounds", inputs={"stamps": json.dumps})
