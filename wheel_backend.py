"""Use Poetry's metadata and audit the native wheel before publishing its platform tag."""

import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from poetry.core.masonry import api as poetry
from poetry.core.masonry.api import build_editable, build_sdist, prepare_metadata_for_build_editable

__all__ = [
    "build_editable",
    "build_sdist",
    "build_wheel",
    "get_requires_for_build_wheel",
    "prepare_metadata_for_build_editable",
]


def get_requires_for_build_wheel(config_settings: dict[str, object] | None = None) -> list[str]:
    del config_settings  # The PEP 517 hook takes this keyword even for fixed requirements.
    return ["auditwheel>=6.8,<7", "patchelf>=0.17"]


def build_wheel(
    wheel_directory: str,
    config_settings: dict[str, object] | None = None,
    metadata_directory: str | None = None,
) -> str:
    output = Path(wheel_directory).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as temp:
        staging = Path(temp)
        name = poetry.build_wheel(temp, config_settings, metadata_directory)
        audited = staging / "audited"
        subprocess.run(
            [
                sys.executable,
                "-m",
                "auditwheel",
                "repair",
                "--plat",
                "auto",
                "-w",
                str(audited),
                str(staging / name),
            ],
            check=True,
        )
        (wheel,) = audited.glob("*.whl")
        wheel.replace(output / wheel.name)
        return wheel.name
