import json
import os
import shutil
from pathlib import Path

import pytest


class ScriptedRclone:
    def __init__(self, *, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.directory = tmp_path / "rclone-bin"
        self.directory.mkdir()
        executable = self.directory / "rclone"
        shutil.copyfile(Path(__file__).parent / "tools/rclone", executable)
        executable.chmod(0o700)
        monkeypatch.setenv("PATH", str(self.directory) + os.pathsep + os.environ["PATH"])
        self.steps: list[dict[str, object]] = []

    def queue(self, op: str, **reply: object) -> None:
        self.steps.append({"op": op, **reply})
        (self.directory / "steps.json").write_text(json.dumps(self.steps))

    def listing(self, rows: list[dict[str, object]]) -> None:
        self.queue("lsjson", stdout=json.dumps(rows))

    @property
    def calls(self) -> list[tuple[list[str], str | None]]:
        lines = (self.directory / "calls.jsonl").read_text().splitlines()
        return [(args, manifest) for args, manifest in map(json.loads, lines)]
