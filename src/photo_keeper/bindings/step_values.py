"""Frozen Python projections and the native operations on their fields."""

from photo_keeper.bindings.library import library
from photo_keeper.bindings.records import keyword_record
from photo_keeper.config.modified_window import ModifiedWindow
from photo_keeper.layout import Layout

_recursive, (_date_source, _delete_source) = library.step_defaults(None)
StepFields = keyword_record(
    "StepConfig",
    module="photo_keeper.config.step_config",
    types={
        "source": str | Layout,
        "destination": Layout,
        "routes": tuple[tuple[str, Layout], ...],
        "window": ModifiedWindow | None,
    },
    defaults={
        "routes": (),
        "recursive": _recursive,
        "date_source": _date_source,
        "delete_source": _delete_source,
    },
)

StepOptions = library.value_class("make_step_options")
