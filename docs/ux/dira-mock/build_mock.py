# ruff: noqa: E501  (HTML templates and colour tables read better unwrapped)
"""Build docs/ux/dira-mock/sidebar-mock.html: a self-contained Phase 0 mock of the collapsible sidebar.

Usage: python3 build_mock.py <lucide-static icons dir> <@fontsource/figtree files dir>
(get both with `npm pack lucide-static @fontsource/figtree` and untar). Icons: Lucide (ISC). Font: Figtree (OFL-1.1),
the fallback for DIRA PRO's typeface until an approved source is provided.
"""

import base64
import json
import re
import sys
from pathlib import Path

ICONS, FONTS = Path(sys.argv[1]), Path(sys.argv[2])
OUT = Path(__file__).with_name("sidebar-mock.html")
ROOT = Path(__file__).resolve().parents[3]


def icon(name: str) -> str:
    svg = (ICONS / f"{name}.svg").read_text()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    svg = re.sub(r'class="[^"]*"', 'class="ico" aria-hidden="true" focusable="false"', svg, count=1)
    return re.sub(r'width="24"\s+height="24"', 'width="20" height="20"', svg)


def font(w: int) -> str:
    b = base64.b64encode((FONTS / f"figtree-latin-{w}-normal.woff2").read_bytes()).decode()
    return f'@font-face{{font-family:"Figtree";font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{b}) format("woff2")}}'


geo = (ROOT / "frontend/src/components/brand/geometry.ts").read_text()
tiles = [
    (t["x"], t["y"], t["w"], t["h"], t["r"], t["role"])
    for t in json.loads(re.search(r"MARK_TILES[^=]*=\s*(\[.*?\]);", geo).group(1))
]
wordmark = re.search(r'WORDMARK_PATH\s*=\s*"([^"]+)"', geo).group(1)
lockup_w = re.search(r"LOCKUP_WIDTH\s*=\s*([\d.]+)", geo).group(1)
rects = "".join(
    f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{"var(--logo-accent)" if role == "acc" else "currentColor"}"/>'
    for x, y, w, h, r, role in tiles
)
lockup = f'<svg viewBox="0 0 {lockup_w} 24" height="22" aria-hidden="true" focusable="false" class="lockup">{rects}<path d="{wordmark}" fill="currentColor"/></svg>'
mark = f'<svg viewBox="0 0 24 24" height="24" aria-hidden="true" focusable="false" class="mark">{rects}</svg>'

GROUPS = [
    (
        "Explore",
        [
            ("Map", "map", True),
            ("Flows", "arrow-right-left", False),
            ("Forecasts", "chart-line", False),
        ],
    ),
    ("Ask", [("Ask Mosaic", "message-circle-question", False)]),
    ("Plan", [("Twin Studio", "flask-conical", False)]),
    ("Trust", [("Trust & audit", "shield-check", False)]),
    (
        "More",
        [
            ("Catalogue", "library", False),
            ("Economic Signals", "wallet", False),
            ("Report", "file-text", False),
            ("About", "info", False),
        ],
    ),
]
lock = (
    icon("lock")
    .replace('width="20" height="20"', 'width="14" height="14"')
    .replace('class="ico"', 'class="ico ico--lock"')
)
nav = []
for gi, (g, items) in enumerate(GROUPS):
    active_group = any(a for _, _, a in items)
    lis = []
    for label, ic, active in items:
        extra = lock + '<span class="sr">(restricted)</span>' if label == "Economic Signals" else ""
        cur = ' aria-current="page"' if active else ""
        lis.append(
            f'<li><a href="#" class="sb-link{" is-active" if active else ""}"{cur} aria-label="{label}{" (restricted)" if extra else ""}" data-tip="{label}">{icon(ic)}<span class="sb-text">{label}</span>{extra}</a></li>'
        )
    nav.append(
        f'<li class="sb-group{" is-active-group" if active_group else ""}"><span class="sb-glabel" id="g{gi}">{g}</span><ul aria-labelledby="g{gi}">{"".join(lis)}</ul></li>'
    )

tokens = (Path(__file__).with_name("tokens.proposed.css")).read_text()
html = f"""<!doctype html><html lang="en-GB" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Mosaic sidebar mock (DIRA PRO Phase 0)</title><style>{font(400)}{font(600)}{font(700)}
{tokens}
{(Path(__file__).with_name("mock.css")).read_text()}</style></head>
<body>
<a class="skip" href="#main">Skip to content</a>
<div class="app" data-sidebar="expanded">
  <header class="mtop"><a href="#" class="mtop-logo" aria-label="Mosaic home">{lockup}</a>
    <button type="button" class="ibtn" id="menu-btn" aria-expanded="false" aria-controls="sidebar" aria-label="Open menu">{icon("menu")}</button></header>
  <div class="scrim" hidden></div>
  <aside class="sb" id="sidebar">
    <div class="sb-top"><a href="#" class="sb-logo" aria-label="Mosaic home" data-tip="Overview">{lockup}{mark}</a>
      <button type="button" class="ibtn sb-close" aria-label="Close menu">{icon("x")}</button></div>
    <nav aria-label="Main" class="sb-nav"><ul class="sb-groups">{"".join(nav)}</ul></nav>
    <div class="sb-bottom">
      <span class="sb-mode" data-tip="Answers are quoted from releases (Extractive mode)">{icon("file-search")}<span class="sb-text">Extractive</span></span>
      <button type="button" class="sb-link sb-btn" aria-label="Switch to dark theme" data-tip="Switch to dark theme" id="theme-btn">{icon("moon")}{icon("sun")}<span class="sb-text">Dark theme</span></button>
      <button type="button" class="sb-link sb-btn" id="collapse-btn" aria-expanded="true" aria-controls="sidebar" aria-label="Collapse sidebar" data-tip="Collapse sidebar  [">{icon("panel-left-close")}{icon("panel-left-open")}<span class="sb-text">Collapse <kbd>[</kbd></span></button>
    </div>
  </aside>
  <div class="content">
    <div class="banner" role="note">Synthetic demo data · No real customer data<span class="banner-more"> · Differentially private releases</span></div>
    <main id="main" tabindex="-1">
      <p class="eyebrow">Explore</p><h1>Map explorer</h1>
      <p class="lede">Each area of Kenya coloured by how many phone lines were seen there at night, week by week.</p>
      <div class="row"><button class="btn btn--primary">Show change</button><button class="btn btn--secondary">Download</button><input class="input" value="Week of 4 Aug 2025" aria-label="Week"></div>
      <div class="card map"><span>Map canvas (MapLibre) · map.resize() after the width transition</span>
        <div class="legend"><b>Phone lines seen at night</b><div class="ramp">{"".join(f'<i style="background:var(--seq-{i})"></i>' for i in range(1, 6))}</div><small>Source: release ID · Synthetic demo data</small></div></div>
    </main>
  </div>
</div>
<script>{(Path(__file__).with_name("mock.js")).read_text()}</script>
</body></html>"""
OUT.write_text(html)
print(OUT, len(html) // 1024, "KB")
