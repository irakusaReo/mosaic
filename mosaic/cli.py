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
    audit = sub.add_parser("audit", help="signed hash-chained audit log (02 §8)")
    audit_sub = audit.add_subparsers(dest="action", metavar="<action>", required=True)
    keygen = audit_sub.add_parser("keygen", help="new Ed25519 key pair; prints the private key")
    keygen.add_argument("--force", action="store_true", help="replace an existing key")
    audit_sub.add_parser("verify", help="verify the committed log, then the runtime log")
    ai = sub.add_parser("ai", help="AI layer from DP releases, seed and geo only (04)")
    ai_sub = ai.add_subparsers(dest="action", metavar="<action>", required=True)
    ai_build = ai_sub.add_parser("build", help="build AI artefacts into data/artifacts/ai")
    ai_build.add_argument(
        "--stage",
        choices=["calibrate", "forecast", "alerts", "ask", "all"],
        default="all",
        help="calibrate = pop_est and ridge LOO (04 §3); forecast = backtests, forecasts (04 §1)",
    )
    twin = sub.add_parser("twin", help="county digital twin from DP releases and AI artefacts (05)")
    twin_sub = twin.add_subparsers(dest="action", metavar="<action>", required=True)
    twin_build = twin_sub.add_parser("build", help="build twin artefacts into data/artifacts/twin")
    twin_build.add_argument(
        "--stage",
        choices=["calibrate", "backtest", "all"],
        default="all",
        help="calibrate = per-county cohorts, kernels and drought shares (05 §1); "
        "backtest = drought back-test (05 §5)",
    )
    return parser


def _twin_build(stage: str) -> int:
    import time

    from mosaic.twin import backtest, calibrate  # pipeline extra (shapely)

    start = time.perf_counter()
    summary: dict[str, object] = {"synthetic": True, "stage": stage, "out": "data/artifacts/twin"}
    if stage in ("calibrate", "all"):
        summary["calibrate"] = calibrate.build()
    if stage in ("backtest", "all"):
        bt = backtest.run()
        summary["backtest"] = {
            k: bt[k]
            for k in (
                "calibration_cutoff",
                "spearman_rho",
                "coverage",
                "n_units",
                "met",
                "shortfall",
            )
        }
    summary["seconds"] = round(time.perf_counter() - start, 1)
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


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
    if args.command == "ai":
        return _ai_build(args.stage)
    if args.command == "twin":
        return _twin_build(args.stage)
    if args.command == "audit":
        return _audit(args.action, getattr(args, "force", False))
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


def _ai_build(stage: str) -> int:
    import time

    from mosaic.ai import alerts, calibrate_ml, forecast  # pipeline extra
    from mosaic.calibration import inputs

    out = inputs.ARTIFACTS_DIR
    summary: dict[str, object] = {
        "synthetic": True,
        "stage": stage,
        "out": str(out.relative_to(inputs.DATA.parent)),
    }
    if stage in ("calibrate", "all"):
        start = time.perf_counter()
        summary["calibrate"] = calibrate_ml.build(
            inputs.RELEASES_DIR, inputs.load_release_units(), inputs.load_census(), out
        )
        summary["calibrate_s"] = round(time.perf_counter() - start, 1)
    if stage in ("forecast", "all"):
        start = time.perf_counter()
        summary["forecast"] = forecast.build(inputs.RELEASES_DIR, out)
        summary["forecast_s"] = round(time.perf_counter() - start, 1)
    if stage in ("alerts", "all"):
        start = time.perf_counter()
        summary["alerts"] = alerts.build(
            inputs.RELEASES_DIR,
            inputs.load_release_units(),
            inputs.load_census(),
            inputs.load_adjacency(),
            out,
        )
        summary["alerts_s"] = round(time.perf_counter() - start, 1)
    if stage in ("ask", "all"):
        from mosaic.ai.ask import corpus

        start = time.perf_counter()
        summary["ask"] = corpus.build(inputs.RELEASES_DIR, inputs.GEO_DIR, out)
        summary["ask_s"] = round(time.perf_counter() - start, 1)
    summary["sizes_kib"] = {
        p.name: round(p.stat().st_size / 1024, 1) for p in sorted(out.iterdir()) if p.is_file()
    }
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


def _audit(action: str, force: bool) -> int:
    from mosaic import audit

    if action == "keygen":
        try:
            b64 = audit.keygen(force=force)
        except audit.KeyExistsError as exc:
            print(exc)
            return 1
        print(f"wrote .keys/audit_ed25519 (gitignored) and {audit.PUBLIC_KEY_PATH.name}")
        print(f"{audit.KEY_ENV}={b64}")
        print("Keep this secret: paste it into Render's environment, never into git or chat.")
        return 0
    paths = [audit.COMMITTED_LOG] + ([audit.RUNTIME_LOG] if audit.RUNTIME_LOG.exists() else [])
    result = audit.verify(paths, audit.load_public_key())
    result["files"] = [str(p.relative_to(audit.COMMITTED_LOG.parents[2])) for p in paths]
    print(json.dumps(result, indent=1))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
