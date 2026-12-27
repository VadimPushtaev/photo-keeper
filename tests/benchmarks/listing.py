"""Measure the installed CLI's listing validation and window selection on Linux."""

import argparse
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


def measure(*, command: Path, count: int) -> None:
    with TemporaryDirectory() as work:
        root = Path(work)
        rows = root / "files.json"
        with rows.open("w") as stream:
            stream.write("[")
            for number in range(count):
                if number:
                    stream.write(",")
                json.dump(
                    {
                        "Path": f"Camera Uploads/2025/holiday/IMG_{number:06d}.jpeg",
                        "Size": number,
                        "ModTime": "2025-01-03T08:13:52.332Z",
                        "Hashes": {"sha256": "a" * 64, "md5": "b" * 32},
                    },
                    stream,
                )
            stream.write("]")
        fake = root / "rclone"
        fake.write_text('#!/bin/sh\nexec /bin/cat "$FIXTURE_LISTING"\n')
        fake.chmod(0o700)
        config = root / "chain.toml"
        config.write_text(
            '[[chains]]\nname="bench"\nenabled=true\n[[chains.steps]]\ntype="copy"\n'
            f'from={{rclone="fixture:camera"}}\nto="{root}/archive"\n'
            "window={modified_from=2026-01-01T00:00:00Z,modified_before=2027-01-01T00:00:00Z}\n"
        )
        subprocess.run(  # noqa: S603
            [
                "/usr/bin/time",
                "-f",
                "%e seconds, %M KiB peak RSS",
                command,
                "--config",
                config,
                "run",
                "bench",
                "--dry-run",
            ],
            env={
                **os.environ,
                "PATH": f"{root}:{os.environ['PATH']}",
                "HOME": work,
                "FIXTURE_LISTING": str(rows),
            },
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", type=Path)
    parser.add_argument("count", type=int)
    args = parser.parse_args()
    measure(command=args.command.resolve(), count=args.count)
