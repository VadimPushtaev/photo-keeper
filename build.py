"""Build the Lean C backend and the CPython extension for Linux/WSL."""

import os
import shlex
import shutil
import subprocess
import sysconfig
from pathlib import Path
from tempfile import TemporaryDirectory


def build() -> None:
    project = Path(__file__).resolve().parent
    subprocess.run(["lake", "build", "PhotoKeeper:static"], cwd=project, check=True)
    prefix = Path(
        subprocess.check_output(["lean", "--print-prefix"], cwd=project, text=True).strip()
    )
    package = project / "src/photo_keeper"
    runtime = package / "_lean_runtime"
    runtime.mkdir(exist_ok=True)
    extension = "_layout" + sysconfig.get_config_var("EXT_SUFFIX")
    build_dir = project / "build"
    build_dir.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build_dir) as directory:
        staging = Path(directory)
        wrapper = staging / "layout_wrap.cxx"
        subprocess.run(
            [
                "swig",
                "-c++",
                "-python",
                "-noproxy",
                "-o",
                wrapper,
                "native/layout.i",
            ],
            cwd=project,
            check=True,
        )
        cxx = shlex.split(os.environ.get("CXX") or sysconfig.get_config_var("CXX"))
        subprocess.run(
            [
                *cxx,
                "-shared",
                "-fPIC",
                "-O2",
                "-pthread",
                f"-I{sysconfig.get_path('include')}",
                f"-I{prefix}/include",
                wrapper,
                ".lake/build/lib/libPhotoKeeper_PhotoKeeper.a",
                f"-L{prefix}/lib/lean",
                "-lleanshared",
                "-Wl,-rpath,$ORIGIN/_lean_runtime",
                "-o",
                staging / extension,
            ],
            cwd=project,
            check=True,
        )
        for source in [
            prefix / "lib/lean/libleanshared.so",
            prefix / "LICENSE",
            prefix / "LICENSES",
        ]:
            shutil.copyfile(source, staging / source.name)
            (staging / source.name).replace(runtime / source.name)
        (staging / extension).replace(package / extension)


if __name__ == "__main__":
    build()
