"""Command-line authentication, configuration inspection, and one-shot copies."""

import argparse
import logging
from collections.abc import Sequence
from pathlib import Path

from photo_keeper.chain.runner import ChainRunner
from photo_keeper.command_args import CommandArgs
from photo_keeper.config.config_error import ConfigError
from photo_keeper.config.config_loader import ConfigLoader
from photo_keeper.errors import KeeperError
from photo_keeper.remote.rclone import Rclone

logger = logging.getLogger(__name__)


class CommandLine:
    def __init__(self) -> None:
        self.parser = argparse.ArgumentParser(
            prog="photo-keeper",
            description="Configurable backup chains for photos and other media.",
        )
        self.parser.add_argument(
            "--config",
            type=Path,
            default=Path("config.toml"),
            help="TOML configuration (default: config.toml)",
        )
        commands = self.parser.add_subparsers(dest="command", required=True)
        commands.add_parser("check-config", help="Validate the chain configuration")
        commands.add_parser("list-chains", help="List configured chains and their enabled status")
        commands.add_parser("login", help="Open interactive rclone remote setup")
        run = commands.add_parser("run", help="Run the configured chain steps once and exit")
        run.add_argument("chain", help="Name of the configured chain")
        run.add_argument(
            "--dry-run", action="store_true", help="Inspect destinations without writing files"
        )

    def run(self, argv: Sequence[str] | None = None) -> int:
        args = self.parser.parse_args(argv, namespace=CommandArgs())

        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
        )
        try:
            return self._execute(args)
        except ConfigError as exc:
            logger.error("%s", exc)
            return 2
        except (KeeperError, OSError) as exc:
            logger.error("%s", exc)
            return 1
        except KeyboardInterrupt:
            logger.error("Interrupted.")
            return 130

    @staticmethod
    def _execute(args: CommandArgs) -> int:
        if args.command == "login":
            config_file = (
                ConfigLoader.load(args.config).rclone_config if args.config.exists() else None
            )
            Rclone(config_file=config_file).configure()
            return 0

        config = ConfigLoader.load(args.config)

        if args.command == "check-config":
            print(f"Configuration valid: {len(config.chains)} chain(s).")
            return 0

        if args.command == "list-chains":
            for configured in config.chains:
                print(f"{configured.name}\t{'enabled' if configured.enabled else 'disabled'}")
            return 0

        chain = next((chain for chain in config.chains if chain.name == args.chain), None)
        if chain is None:
            logger.error("Unknown chain: %s", args.chain)
            return 2
        if not chain.enabled:
            logger.error("Chain %r is disabled.", chain.name)
            return 2

        result = ChainRunner(client=Rclone(config_file=config.rclone_config)).run(
            chain=chain, dry_run=args.dry_run
        )
        print(
            f"{'Dry run' if args.dry_run else 'Run'} {chain.name}: "
            f"copied={result.copied}, unchanged={result.unchanged}, planned={result.planned}, "
            f"sorted={result.sorted}, sort_unchanged={result.sort_unchanged}, "
            f"sort_planned={result.sort_planned}, "
            f"source_deleted={result.source_deleted}, raw_deleted={result.raw_deleted}, "
            f"source_delete_planned={result.source_delete_planned}, "
            f"raw_delete_planned={result.raw_delete_planned}, "
            f"failed={result.failed}."
        )
        return 1 if result.failed else 0
