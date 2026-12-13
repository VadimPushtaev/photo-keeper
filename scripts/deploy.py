"""Install the committed checkout for cron and atomically select the verified release."""

import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path


def deploy(project: Path, destination: Path) -> None:
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project, text=True).strip()
    releases = destination / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        staging = Path(tmp)
        # pip checks out this commit and its pinned submodule in a separate build directory.
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pip",
                "wheel",
                "--wheel-dir",
                staging,
                f"photo-keeper @ git+{project.as_uri()}@{revision}",
            ],
            cwd=staging,
            check=True,
        )
        # Console scripts embed this absolute path. Create the venv at its permanent location.
        release = Path(tempfile.mkdtemp(prefix=f"{revision[:12]}-", dir=releases))
        try:
            venv.create(release, with_pip=True, symlinks=True)
            subprocess.run(
                [
                    release / "bin/python",
                    "-I",
                    "-m",
                    "pip",
                    "--isolated",
                    "install",
                    "--no-index",
                    "--find-links",
                    staging,
                    "photo-keeper",
                ],
                cwd=staging,
                check=True,
            )
            subprocess.run(
                [release / "bin/photo-keeper", "--help"],
                cwd=staging,
                env={k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME"}},
                stdout=subprocess.DEVNULL,
                check=True,
            )
        except BaseException:
            shutil.rmtree(release)
            raise

        link = staging / "current"
        link.symlink_to(release)
        link.replace(destination / "current")
    print(f"Deployed {revision} to {release}")


if __name__ == "__main__":
    deploy(Path(__file__).resolve().parents[1], Path.home() / ".local/share/photo-keeper")
