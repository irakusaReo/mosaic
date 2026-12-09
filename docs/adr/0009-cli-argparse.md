# ADR-0009: argparse for the `mosaic` CLI

(ADR-0007 and ADR-0008 are reserved for the OpenDP and Mesa API notes in P05 and P16.)

**Context:** P01 asks for a `mosaic` command (Typer or argparse). The CLI only dispatches pipeline stages (`mosaic geo build`, `mosaic synth build`, `mosaic releases build [--rebuild]`, `mosaic audit keygen|verify`, …) that the Makefile calls. The runtime install on Render must stay small (ADR-0006).

**Decision:** use the standard library's `argparse`, with one subparser per stage registered by the row that implements it. Entry point `mosaic = "mosaic.cli:main"` in `pyproject.toml`; `main(argv)` returns an exit code.

**Consequences:** no extra runtime dependency and no third-party API to verify; slightly more boilerplate than Typer and no automatic shell completion, which the demo does not need.
