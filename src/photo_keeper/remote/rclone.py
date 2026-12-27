from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from photo_keeper._lean_runtime.library import Listing
    from photo_keeper.json_value import JsonValue

import re
import subprocess
from datetime import datetime
from pathlib import Path

from photo_keeper.bindings.listings import listing_row, snapshot
from photo_keeper.errors import KeeperError

_HASH_LENGTHS = {"sha256": 64, "dropbox": 64, "sha1": 40, "md5": 32, "quickxor": 40, "mailru": 40}
HOLD_FOLDER = ".photo-keeper-cleanup"


class Rclone:
    def __init__(
        self, *, config_file: Path | None = None, requests_per_second: float | None = None
    ) -> None:
        self.config_file = config_file
        self.requests_per_second = requests_per_second

    def with_request_limit(self, requests_per_second: float) -> Rclone:
        return Rclone(config_file=self.config_file, requests_per_second=requests_per_second)

    def _run(
        self, *arguments: str, inherit_output: bool = False, input_text: str | None = None
    ) -> str:
        command = ["rclone"]
        if self.config_file is not None:
            command.extend(("--config", str(self.config_file)))
        if self.requests_per_second is not None:
            command.extend(("--tpslimit", str(self.requests_per_second), "--tpslimit-burst", "1"))
        try:
            result = subprocess.run(  # noqa: S603 -- rclone receives an argv list.
                [*command, *arguments],
                check=True,
                text=True,
                capture_output=not inherit_output,
                input=input_text,
            )
        except FileNotFoundError as exc:
            raise KeeperError("rclone is required and must be available on PATH.") from exc
        except subprocess.CalledProcessError as exc:
            stderr: str | None = exc.stderr  # subprocess.run uses text=True.
            detail = (stderr or "").strip()
            message = f"rclone {arguments[0]} failed (exit {exc.returncode})"
            raise KeeperError(f"{message}: {detail}" if detail else message) from exc
        return result.stdout or ""

    def configure(self) -> None:
        self._run("config", inherit_output=True)

    def list_files(self, *, source: str, recursive: bool) -> Listing:
        flags = ("--recursive",) if recursive else ()
        output = self._run("lsjson", "--files-only", "--hash", *flags, "--", source)
        try:
            items: JsonValue = json.loads(output)
        except ValueError as exc:
            raise KeeperError("rclone returned invalid listing JSON.") from exc
        if not isinstance(items, list):
            raise KeeperError("rclone returned an invalid file listing.")
        files = [self._parse_file(item) for item in items]
        seen: set[Path] = set()
        for path, _ in files:
            if path in seen:
                raise KeeperError(f"rclone listed multiple files at {path}. Resolve the duplicate.")
            seen.add(path)
        # Leave recovery copies created by earlier versions out of normal chains.
        if source.partition(":")[2] in {"", "/"}:
            files = [(path, row) for path, row in files if path.parts[0].casefold() != HOLD_FOLDER]
        return snapshot(row for _, row in files)

    def download_batch(self, *, source: str, paths: Sequence[Path], target: Path) -> None:
        self._run(
            "copy",
            "--files-from-raw",
            "-",
            "--no-traverse",
            "--no-unicode-normalization",
            "--transfers",
            "4",
            "--stats",
            "5s",
            "--stats-one-line",
            "--stats-log-level",
            "NOTICE",
            "--",
            source,
            str(target),
            inherit_output=True,
            input_text=self._manifest(paths),
        )

    def delete_files(self, *, source: str, paths: Sequence[Path]) -> None:
        if not paths:
            return
        folder = source.partition(":")[2].strip("/")
        if not folder or folder.split("/")[0].casefold() == HOLD_FOLDER:
            raise KeeperError("Source cleanup requires a named folder outside the recovery area.")
        self._run(
            "delete",
            "--files-from-raw",
            "-",
            "--no-traverse",
            "--no-unicode-normalization",
            "--retries",
            "1",
            "--",
            source,
            input_text=self._manifest(paths),
        )

    def hashsum(self, *, kind: str, path: Path) -> str:
        output = self._run("hashsum", kind, "--", str(path))
        digest = output.split(maxsplit=1)[0] if output.strip() else ""
        if not re.fullmatch(rf"[0-9a-fA-F]{{{_HASH_LENGTHS[kind]}}}", digest):
            raise KeeperError(f"rclone returned an invalid {kind} checksum for {path}.")
        return digest.lower()

    @staticmethod
    def _manifest(paths: Sequence[Path]) -> str:
        return "".join(f"{path.as_posix()}\n" for path in paths)

    @staticmethod
    def _parse_file(item: JsonValue) -> tuple[Path, dict[str, JsonValue]]:
        if not isinstance(item, dict):
            raise KeeperError("rclone returned an invalid file listing.")
        name = item.get("Path")
        if not isinstance(name, str) or any(
            part in {"", ".", ".."}
            or "\\" in part
            or ":" in part
            or any(char < " " for char in part)
            for part in name.split("/")
        ):
            raise KeeperError(f"rclone returned an unsafe file path: {name!r}")
        size = item.get("Size")
        if type(size) is not int or size < -1:
            raise KeeperError(f"rclone returned an invalid size for {name!r}.")

        timestamp = item.get("ModTime")
        try:
            if timestamp and not isinstance(timestamp, str):
                raise ValueError("Expected a timestamp string")
            modified = (
                datetime.fromisoformat(timestamp)
                if isinstance(timestamp, str) and timestamp
                else None
            )
        except (ValueError, TypeError) as exc:
            raise KeeperError(
                f"rclone returned an invalid modification date for {name!r}."
            ) from exc
        if modified is not None and modified.year == 1:
            modified = None  # rclone uses Go's zero time for unavailable dates.

        hashes = item.get("Hashes") or {}
        if not isinstance(hashes, dict):
            raise KeeperError(f"rclone returned invalid hashes for {name!r}.")
        for kind, length in _HASH_LENGTHS.items():
            digest = hashes.get(kind)
            if (
                digest
                and isinstance(digest, str)
                and re.fullmatch(rf"[0-9a-fA-F]{{{length}}}", digest)
            ):
                return Path(name), listing_row(
                    path=Path(name), size=size, modified=modified, checksum=(kind, digest.lower())
                )
        return Path(name), listing_row(path=Path(name), size=size, modified=modified, checksum=None)
