"""Read capture dates from downloaded photos and videos."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True, kw_only=True)
class MediaInfo:
    capture_date: date | None
    has_camera: bool
