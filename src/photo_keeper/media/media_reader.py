import json
import subprocess
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

from photo_keeper.errors import KeeperError
from photo_keeper.media.media_info import MediaInfo

if TYPE_CHECKING:
    from photo_keeper.json_value import JsonValue

_CAPTURE_TAGS = ("DateTimeOriginal", "CreationDate", "MediaCreateDate", "CreateDate")


class MediaReader:
    @staticmethod
    def read(path: Path) -> MediaInfo:
        try:
            result = subprocess.run(  # noqa: S603 -- pass the filename as one argument to ExifTool.
                [  # noqa: S607 -- use ExifTool from PATH.
                    "exiftool",
                    "-j",
                    *("-" + tag for tag in _CAPTURE_TAGS),
                    "-EXIF:Make",
                    "-EXIF:Model",
                    str(path),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        except FileNotFoundError as exc:
            raise KeeperError(
                "ExifTool is required for capture dates. Install libimage-exiftool-perl."
            ) from exc
        # ExifTool can exit 1 for an empty file or an unsupported format and still emit JSON.
        try:
            records: JsonValue = json.loads(result.stdout)
            if (
                not isinstance(records, list)
                or len(records) != 1
                or not isinstance(records[0], dict)
                or result.returncode not in (0, 1)
            ):
                raise ValueError("Unexpected ExifTool response")
            tags = records[0]
        except ValueError as exc:
            raise KeeperError(f"ExifTool could not inspect {path.name}.") from exc

        has_camera = any(str(tags.get(key) or "").strip() for key in ("Make", "Model"))
        for tag in _CAPTURE_TAGS:
            value = tags.get(tag)
            if isinstance(value, str):
                try:
                    return MediaInfo(
                        capture_date=date.fromisoformat(value[:10].replace(":", "-")),
                        has_camera=has_camera,
                    )
                except ValueError:
                    continue
        return MediaInfo(capture_date=None, has_camera=has_camera)

    @classmethod
    def capture_year(cls, path: Path) -> int | None:
        captured = cls.read(path).capture_date
        return captured.year if captured is not None else None
