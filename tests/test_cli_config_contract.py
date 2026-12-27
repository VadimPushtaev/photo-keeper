"""Configuration contracts at the installed command, independent of binding classes."""

import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("content", "command", "status", "expected"),
    [
        (
            (
                '[[chains]]\nname = "camera"\nenabled = true\nsource = "cloud:album"\n'
                'destination = "/photos"\nsort_by_month = true\n'
                '[[chains]]\nname = "spare"\n'
            ),
            "list-chains",
            0,
            "camera\tenabled\nspare\tdisabled",
        ),
        (
            '[[chains]]\nname = "pad"\n[[chains]]\nname = "pad"\nenabled = 1',
            "check-config",
            2,
            "Duplicate chain name: 'pad'.",
        ),
        (
            (
                '[[chains]]\nname = "phone"\n[[chains.steps]]\ntype = "copy"\n'
                'from = {local="/in"}\nto="/in/nested"\n[[chains.steps]]\nwrong = 3'
            ),
            "check-config",
            2,
            "Chain #1 step 1 output overlaps",
        ),
        (
            (
                '[[chains]]\nname = "phone"\n[[chains.steps]]\ntype = "copy"\n'
                'from = {rclone="cloud:in"}\nto="/out"\n'
                "window={modified_from=2025-01-01T10:01:00+02:00,"
                "modified_before=2025-01-01T08:01:00Z}"
            ),
            "check-config",
            2,
            "modified_from must precede modified_before",
        ),
        ("x = 2025-01-01T23:59:60Z", "check-config", 2, "Cannot load"),
        ('[[chains]]\nname = "camera\\u0000x"', "check-config", 2, "control characters"),
    ],
)
def test_main__configuration_contract(
    *, tmp_path: Path, content: str, command: str, status: int, expected: str
) -> None:
    config = tmp_path / "chain.toml"
    config.write_text(content, encoding="utf-8")
    result = subprocess.run(  # noqa: S603 -- Exercise the installed CLI with fixture arguments.
        [Path(sys.executable).with_name("photo-keeper"), "--config", config, command],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == status
    assert expected in (result.stdout if status == 0 else result.stderr)
