"""`mosaic` command-line entry point (argparse; see docs/adr/0009-cli-argparse.md).

Subcommands (geo, synth, releases, audit, ...) are registered by the rows that implement them.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from mosaic import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mosaic",
        description="Mosaic demo pipeline (synthetic data only).",
    )
    parser.add_argument("--version", action="version", version=f"mosaic {__version__}")
    parser.add_subparsers(dest="command", metavar="<command>")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
