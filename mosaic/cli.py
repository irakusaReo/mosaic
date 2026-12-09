"""`mosaic` command-line entry point (argparse; see docs/adr/0009-cli-argparse.md).

Subcommands (geo, synth, releases, audit, ...) are registered by the rows that implement them.
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence

from mosaic import __version__


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mosaic",
        description="Mosaic demo pipeline (synthetic data only).",
    )
    parser.add_argument("--version", action="version", version=f"mosaic {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="<command>")
    geo = sub.add_parser("geo", help="boundaries, census join and release units (03 §1)")
    geo_sub = geo.add_subparsers(dest="action", metavar="<action>", required=True)
    geo_sub.add_parser("build", help="download pinned boundaries and build data/geo")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    if args.command == "geo":
        return _geo_build()
    return 0


def _geo_build() -> int:
    from mosaic.geo.build import build  # pipeline extra; imported only when used

    summary = build()
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
