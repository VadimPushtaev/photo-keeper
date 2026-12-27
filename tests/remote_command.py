import json
from pathlib import Path


def remote_config(
    directory: Path,
    *,
    source: str = "cloud:camera",
    template: str = "",
    options: str = "",
    rclone_config: bool = False,
) -> tuple[Path, Path]:
    root = directory / "archive"
    root.mkdir(exist_ok=True)
    config = directory / "chain.toml"
    header = '[rclone]\nconfig_file = "config with spaces"\n' if rclone_config else ""
    config.write_text(
        header + '[[chains]]\nname = "camera"\nenabled = true\n'
        '[[chains.steps]]\ntype = "copy"\n'
        f'from = {{rclone = {json.dumps(source)}}}\nto = "{root / template}"\n' + options
    )
    return config, root
