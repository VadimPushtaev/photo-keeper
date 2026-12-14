"""Bundle the lean.py runtime and the native Lean library for Linux/WSL."""

import ast
import runpy
import shlex
import shutil
import subprocess
import sysconfig
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TypedDict, cast

from pycparser import CParser
from pycparser.c_ast import FileAST

PROJECT = Path(__file__).resolve().parent
UPSTREAM = PROJECT / "vendor/lean.py"
DEST = PROJECT / "src/photo_keeper/_lean_runtime"


class _HeaderParser(TypedDict):
    """The three functions read from the pinned lean.py build script."""

    _preprocess: Callable[[Path], Path]
    extract_defines: Callable[[Path], dict[str, int]]
    _classify: Callable[[FileAST, dict[str, int], Path], object]


def write_header_model(header: Path, dest: Path) -> None:
    """Run upstream's ABI discovery at build time, including on glibc systems."""
    source = UPSTREAM / "lean_py/_parse.py"
    parser = cast("_HeaderParser", runpy.run_path(str(source)))
    cleaned = parser["_preprocess"](header)
    try:
        # glibc declares math functions taking _Float128. lean.py only extracts Lean symbols.
        tree = CParser().parse("typedef long double _Float128;\n" + cleaned.read_text())
    finally:
        cleaned.unlink()
    model = parser["_classify"](tree, parser["extract_defines"](header), header)
    lines = source.read_text().splitlines(keepends=True)
    classes = [
        "".join(lines[node.decorator_list[0].lineno - 1 : node.end_lineno])
        for node in ast.parse(source.read_text()).body
        if isinstance(node, ast.ClassDef)
    ]
    dest.write_text(
        "from dataclasses import dataclass, field\n"
        + "\n".join(classes)
        + f"\ndef get_header_model():\n    return {model!r}\n"
    )


def build() -> None:
    if not (UPSTREAM / "LeanPy/Attr.lean").exists():
        raise RuntimeError("Initialize lean.py with git submodule update --init")
    subprocess.run(
        ["lake", "build", "PhotoKeeper:static", "LeanPyFFI:static"], cwd=PROJECT, check=True
    )
    prefix = Path(
        subprocess.check_output(["lean", "--print-prefix"], cwd=PROJECT, text=True).strip()
    )
    libs = PROJECT / ".lake/build/lib"
    DEST.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=DEST.parent) as tmp:
        stage = Path(tmp)
        # Keep the upstream Python modules private so an application's own lean_py can coexist.
        for module in (
            "_runtime",
            "base_types",
            "exceptions",
            "lean_ffi",
            "library",
            "marshal",
            "registry",
            "stubgen",
            "utils",
            "value_class",
        ):
            source = (UPSTREAM / f"lean_py/{module}.py").read_text()
            (stage / f"{module}.py").write_text(source.replace("from lean_py.", "from ."))
        (stage / "__init__.py").write_text(
            "from pathlib import Path\nfrom . import utils\n"
            "utils.bundle_dir = lambda: Path(__file__).resolve().parent\n"
        )
        write_header_model(prefix / "include/lean/lean.h", stage / "_parse.py")
        compiler: object = sysconfig.get_config_var("CC")
        if not isinstance(compiler, str):
            raise RuntimeError("Python does not specify a C compiler in sysconfig.")  # noqa: TRY004
        subprocess.run(
            [
                *shlex.split(compiler),
                "-shared",
                "-fPIC",
                "-O2",
                f"-I{prefix}/include",
                UPSTREAM / "LeanPy/native/python_bridge.c",
                "-Wl,--whole-archive",
                libs / "libPhotoKeeper_PhotoKeeper.a",
                "-Wl,--no-whole-archive",
                libs / "libPhotoKeeper_LeanPyFFI.a",
                f"-L{prefix}/lib/lean",
                "-lleanshared",
                "-ldl",
                "-Wl,-rpath,$ORIGIN",
                "-o",
                stage / "libPhotoKeeper.so",
            ],
            check=True,
        )
        for lib in (prefix / "lib/lean/libleanshared.so", prefix / "LICENSE", prefix / "LICENSES"):
            shutil.copyfile(lib, stage / lib.name)
        shutil.copyfile(UPSTREAM / "LICENSE", stage / "LICENSE-lean.py")
        for built in stage.iterdir():
            built.replace(DEST / built.name)


if __name__ == "__main__":
    build()
