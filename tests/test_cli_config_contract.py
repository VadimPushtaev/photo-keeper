"""Configuration contracts at the installed command, independent of binding classes."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.config_command import command, rejected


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


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        (
            'name="phone"\nsource="cloud:/.PHOTO-KEEPER-CLEANUP/photos"',
            "reserved cleanup holding area",
        ),
        ('name="\u3000phone"', "surrounding whitespace"),
        (
            'name="phone"\n[[chains.steps]]\ntype="sort"\nfrom="previous"\nto="/archive"',
            "after step 1",
        ),
        (
            (
                'name="phone"\n[[chains.steps]]\ntype="organize"\nfrom={local="/in"}\n'
                'to="/archive/{year}/{year}"'
            ),
            "invalid folder or date placeholder",
        ),
    ],
)
def test_main__config_validation_through_command(tmp_path: Path, body: str, reason: str) -> None:
    config = tmp_path / "chain.toml"
    config.write_text("[[chains]]\n" + body)
    rejected(config, reason)


def test_main__missing_config_retains_undecodable_filename(tmp_path: Path) -> None:
    name = os.fsencode(tmp_path) + b"/invalid-\xfe.toml"
    result = subprocess.run(  # noqa: S603 -- Known executable and fixture path.
        [Path(sys.executable).with_name("photo-keeper"), "--config", name, "check-config"],
        cwd=tmp_path,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 2
    assert b"Cannot load " + os.fsencode(tmp_path) + b"/invalid-\\udcfe.toml: " in result.stderr


@pytest.mark.parametrize(
    ("content", "status"),
    [
        ('[rclone]\nconfig_file="~no-such-photo-keeper-user/rclone.conf"', 1),
        ('[[chains]]\nname="phone"\ndestination="~no-such-photo-keeper-user/photos"', 1),
        (
            '[[chains]]\nname="phone"\n[[chains.steps]]\ntype="copy"\n'
            'from={local="/in"}\nto="~no-such-photo-keeper-user/photos"',
            2,
        ),
    ],
)
def test_main__home_lookup_distinguishes_host_errors_from_config_errors(
    tmp_path: Path, content: str, status: int
) -> None:
    config = tmp_path / "chain.toml"
    config.write_text(content)
    result = command(config, "check-config", status=status)
    assert "home directory" in result.stderr.lower()
