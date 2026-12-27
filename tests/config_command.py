"""Run fixture chains using the installed CLI, with real subprocess argument handling."""

import hashlib
import re
import subprocess
import sys
from pathlib import Path


def command(path: Path, *args: str, status: int = 0) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(  # noqa: S603 -- Known executable and fixture arguments.
        [Path(sys.executable).with_name("photo-keeper"), "--config", path, *args],
        cwd=path.parent.parent,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    assert result.returncode == status, (result.stdout, result.stderr)
    return result


def rejected(path: Path, message: str) -> None:
    result = command(path, "check-config", status=2)
    assert re.search(message, result.stderr), result.stderr


def counts(result: subprocess.CompletedProcess[str]) -> dict[str, int]:
    return {key: int(n) for key, n in re.findall(r"\b(\w+)=(\d+)\b", result.stdout)}


def listed(name: str, content: str, modified: str | None = None) -> dict[str, object]:
    payload = content.encode()
    return {
        "Path": name,
        "Size": len(payload),
        "ModTime": modified,
        "Hashes": {"sha256": hashlib.sha256(payload).hexdigest()},
    }
