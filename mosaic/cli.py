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
    synth = sub.add_parser(
        "synth", help="synthetic world (03 §2); writes only the gitignored raw folder"
    )
    synth_sub = synth.add_subparsers(dest="action", metavar="<action>", required=True)
    synth_build = synth_sub.add_parser("build", help="build the synthetic world")
    synth_build.add_argument(
        "--stage",
        choices=["population", "all"],
        default="all",
        help="population = sites and SIMs (03 §2.1-2.2); all = plus weekly dynamics (03 §2.3-4)",
    )
    releases = sub.add_parser("releases", help="DP release catalogue (02 §1-7)")
    rel_sub = releases.add_subparsers(dest="action", metavar="<action>", required=True)
    rel_build = rel_sub.add_parser("build", help="build every release and charge the ledger")
    rel_build.add_argument(
        "--rebuild",
        action="store_true",
        help="wipe the release folders and the ledger first (otherwise the ledger is charged)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 2
    if args.command == "geo":
        return _geo_build()
    if args.command == "synth":
        return _synth_build(args.stage)
    if args.command == "releases":
        return _releases_build(args.rebuild)
    return 0


def _geo_build() -> int:
    from mosaic.geo.build import build  # pipeline extra; imported only when used

    summary = build()
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


def _synth_build(stage: str) -> int:
    import resource
    import time

    from mosaic.synth.build import build_all  # pipeline extra
    from mosaic.synth.population import build_population

    start = time.perf_counter()
    summary = build_population() if stage == "population" else build_all()
    summary["stage"] = stage
    summary["runtime_s"] = round(time.perf_counter() - start, 2)
    peak_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # Linux reports KiB
    summary["peak_rss_mib"] = round(peak_kib / 1024, 1)
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


def _releases_build(rebuild: bool) -> int:
    import time

    from mosaic.dp import BudgetExceeded
    from mosaic.releases.build import build_releases  # pipeline extra

    start = time.perf_counter()
    try:
        summary = build_releases(rebuild=rebuild)
    except BudgetExceeded as exc:
        print(f"BudgetExceeded: {exc}. Nothing was written. Use --rebuild to start from scratch.")
        return 1
    summary["runtime_s"] = round(time.perf_counter() - start, 2)
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
