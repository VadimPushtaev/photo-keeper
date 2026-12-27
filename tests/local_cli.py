"""Build disposable local chains for the installed CLI's acceptance cases."""

import json
from pathlib import Path


def organize_command(
    directory: Path, *, date_source: str = "capture", delete: bool = False
) -> tuple[Path, Path, list[str]]:
    raw = directory / "input"
    archive = directory / "archive"
    raw.mkdir()
    archive.mkdir()
    config = directory / "config.toml"
    config.write_text(
        '[[chains]]\nname = "local"\nenabled = true\n[[chains.steps]]\ntype = "organize"\n'
        f'from = {{local = "{raw}"}}\nto = "{archive}/{{year}}/{{month}}"\n'
        'routes = { video = "video", png = "screen", jpeg_without_camera = "pics" }\n'
        f'date_source = "{date_source}"\ndelete_source = {json.dumps(delete)}\n'
    )
    return raw, archive, ["--config", str(config), "run", "local"]


def legacy_command(
    directory: Path, *, source: bool = False, raw: bool = False, sort: bool = True
) -> tuple[Path, list[str]]:
    archive = directory / "archive"
    archive.mkdir(exist_ok=True)
    config = directory / "config.toml"
    config.write_text(
        '[[chains]]\nname = "old"\nenabled = true\nsource = "cloud:camera"\n'
        f'destination = "{archive}"\nsubdirectory = "phone/__raw__"\n'
        f'sort_by_month = {json.dumps(sort)}\ndate_source = "modified"\n'
        f"delete = {{ source = {json.dumps(source)}, raw = {json.dumps(raw)}, archive = true }}\n"
    )
    return archive / "2025/phone", ["--config", str(config), "run", "old"]


def local_chain(tmp_path: Path) -> tuple[Path, Path, list[str]]:
    source = tmp_path / "source"
    archive = tmp_path / "archive"
    source.mkdir()
    archive.mkdir()
    config = tmp_path / "local.toml"
    config.write_text(
        '[[chains]]\nname = "local"\nenabled = true\n[[chains.steps]]\ntype = "copy"\n'
        f'from = {{ local = "{source}" }}\nto = "{archive}"\n'
        'date_source = "modified"\ndelete_source = true\n'
    )
    return source, archive, ["--config", str(config), "run", "local"]
