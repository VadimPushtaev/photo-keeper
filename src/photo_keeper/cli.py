"""Console entry point for the compiled Photo Keeper application."""

import logging
import sys
from collections.abc import Sequence

from photo_keeper.bindings.library import library


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    args = sys.argv[1:] if argv is None else argv
    try:
        return library.run_cli([list(arg.encode("utf-8", "surrogatepass")) for arg in args])
    except KeyboardInterrupt:
        logging.getLogger("photo_keeper").error("Interrupted.")  # noqa: TRY400
        return 130
