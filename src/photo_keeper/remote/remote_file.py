from datetime import datetime
from pathlib import Path

from photo_keeper.bindings.records import keyword_record

RemoteFile = keyword_record(
    "RemoteFile", module=__name__, types={"path": Path, "modified": datetime | None}
)
