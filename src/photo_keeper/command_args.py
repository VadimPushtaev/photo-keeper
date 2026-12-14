from argparse import Namespace
from pathlib import Path


class CommandArgs(Namespace):
    """Fields populated by the command-line parser."""

    command: str
    config: Path
    chain: str
    dry_run: bool
