"""Console entry point for photo-keeper."""

from collections.abc import Sequence

from photo_keeper.command_line import CommandLine


def main(argv: Sequence[str] | None = None) -> int:
    return CommandLine().run(argv)
