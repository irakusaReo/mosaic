# ruff: noqa: E501  (generator: long inline HTML/SVG templates)
"""Build the shipped Mosaic brand assets (direction A, "Merged Field").

Writes:
  frontend/public/brand/*.svg           mark, lockups, favicon, og-image source
  frontend/src/components/brand/geometry.ts   mark + wordmark geometry for the app header
  docs/brand/contrast.json              measured WCAG contrast ratios
PNG exports are rendered afterwards by docs/brand/tools/render_png.cjs (Playwright).

Usage (repo root):
    python docs/brand/tools/build_brand.py --fonts /path/to/unpacked/fontsource
--fonts holds fontsource-ibm-plex-sans-*/ (from `npm pack @fontsource/ibm-plex-sans`).
Needs fonttools + brotli. The wordmark is outlined, so no asset loads a font.
"""

from __future__ import annotations

import argparse
import glob
import html
import json
import os
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[3]
PUB = ROOT / "frontend" / "public" / "brand"
GEO_TS = ROOT / "frontend" / "src" / "components" / "brand" / "geometry.ts"
DOCS = ROOT / "docs" / "brand"

# --- colour (existing tokens in frontend/src/styles/tokens.css) -------------
SLATE_900 = "#0f172a"  # ink on light; app-icon / OG background
SLATE_50 = "#f8fafc"  # ink on dark (reversed)
GREEN_700 = "#007a39"  # --accent (light)
GREEN_500 = "#00a651"  # --brand / --accent (dark)
WHITE = "#ffffff"
BLACK = "#000000"
SLATE_300 = "#cbd5e1"
SLATE_400 = "#94a3b8"

TAGLINE = "Insight, not individuals."
MAX_SVG_BYTES = 4096


def f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# --- mark geometry: 24-unit grid -------------------------------------------
# 3x3 field: tile 7, gap 1.5 (pitch 8.5). Four cells merge into one block
# (small-area merging, accent colour). Singles carry a fixed, small inset
# ("noise") so no tile is the reference size. The largest inset sits at the
# outer corner, furthest from the merged block.
TILE, GAP = 7.0, 1.5
PITCH = TILE + GAP
BLOCK = (0.0, PITCH, 2 * TILE + GAP, 2 * TILE + GAP, 2.25)  # x, y, w, h, r
SINGLES_NOISE = [((0, 0), 0.0), ((1, 0), 0.35), ((2, 0), 0.9), ((2, 1), 0.5), ((2, 2), 0.2)]
SINGLE_R = 1.6


def mark_tiles() -> list[tuple[float, float, float, float, float, str]]:
    out = [(*BLOCK, "acc")]
    for (cx, cy), inset in SINGLES_NOISE:
        s = TILE - 2 * inset
        out.append((cx * PITCH + inset, cy * PITCH + inset, s, s, SINGLE_R, "ink"))
    return out


# --- 16 px optical cut: 16-unit grid snapped to whole pixels ----------------
# tile 4, gap 2 (gaps would vanish at 1.5/24 = 1 px). Noise survives as one
# whole tile shrunk by 1 px (sub-pixel insets would only blur).
def favicon_tiles() -> list[tuple[float, float, float, float, float, str]]:
    return [
        (0, 6, 10, 10, 1.5, "acc"),
        (0, 0, 4, 4, 1, "ink"),
        (6, 0, 4, 4, 1, "ink"),
        (12, 0, 3, 3, 0.75, "ink"),
        (12, 6, 4, 4, 1, "ink"),
        (12, 12, 4, 4, 1, "ink"),
    ]


def rects(tiles, ink, acc, dx=0.0, dy=0.0, k=1.0) -> str:
    parts = []
    for x, y, w, h, r, role in tiles:
        fill = acc if role == "acc" else ink
        parts.append(
            f'<rect x="{f(dx + x * k)}" y="{f(dy + y * k)}" width="{f(w * k)}" height="{f(h * k)}" '
            f'rx="{f(r * k)}" fill="{fill}"/>'
        )
    return "".join(parts)


def svg(viewbox: str, title: str, body: str, extra: str = "") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{viewbox}" role="img">'
        f"<title>{html.escape(title)}</title>{extra}{body}</svg>"
    )


# --- wordmark ---------------------------------------------------------------
class Word:
    def __init__(self, fontdir: str, weight: int):
        pat = os.path.join(
            fontdir,
            "fontsource-ibm-plex-sans-*",
            "package",
            "files",
            f"ibm-plex-sans-latin-{weight}-normal.woff",
        )
        hits = glob.glob(pat)
        if not hits:
            raise SystemExit(f"font not found: {pat}")
        self.font = TTFont(hits[0])
        self.gs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.cap = self.font["OS/2"].sCapHeight
        self.hmtx = self.font["hmtx"]

    def path(self, text: str, cap_target: float, x0: float = 0.0, y_cap_top: float = 0.0):
        """Outline text so its cap height is cap_target; cap top at y_cap_top. Returns (d, width)."""
        k = cap_target / self.cap
        pen = SVGPathPen(self.gs, ntos=f)
        x = 0.0
        for ch in text:
            g = self.cmap[ord(ch)]
            self.gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x0 + x * k, y_cap_top + cap_target)))
            x += self.hmtx[g][0]
        return pen.getCommands(), x * k


# --- WCAG 2.x contrast ------------------------------------------------------
def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def lum(hexc: str) -> float:
    h = hexc.lstrip("#")
    r, g, b = (int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def build(fontdir: str) -> None:
    PUB.mkdir(parents=True, exist_ok=True)
    GEO_TS.parent.mkdir(parents=True, exist_ok=True)
    word = Word(fontdir, 600)
    word_r = Word(fontdir, 400)
    files: dict[str, str] = {}
    tiles = mark_tiles()

    files["mosaic-mark.svg"] = svg("0 0 24 24", "Mosaic", rects(tiles, SLATE_900, GREEN_700))
    files["mosaic-mark-mono.svg"] = svg("0 0 24 24", "Mosaic", rects(tiles, BLACK, BLACK))
    files["mosaic-mark-mono-white.svg"] = svg("0 0 24 24", "Mosaic", rects(tiles, WHITE, WHITE))
    files["mosaic-mark-reversed.svg"] = svg(
        "0 0 24 24", "Mosaic", rects(tiles, SLATE_50, GREEN_500)
    )

    # horizontal lockup: mark 24, gap 8 (1/3 mark), wordmark cap height 13
    H_CAP, H_GAP = 13.0, 8.0
    d_h, w_h = word.path("Mosaic", H_CAP, 24 + H_GAP, (24 - H_CAP) / 2)
    h_w = 24 + H_GAP + w_h
    files["mosaic-lockup-horizontal.svg"] = svg(
        f"0 0 {f(h_w)} 24",
        "Mosaic",
        rects(tiles, SLATE_900, GREEN_700) + f'<path fill="{SLATE_900}" d="{d_h}"/>',
    )
    files["mosaic-lockup-horizontal-reversed.svg"] = svg(
        f"0 0 {f(h_w)} 24",
        "Mosaic",
        rects(tiles, SLATE_50, GREEN_500) + f'<path fill="{SLATE_50}" d="{d_h}"/>',
    )

    # stacked lockup: mark 24 centred over the wordmark, gap 6 (1/4 mark), cap height 10
    S_CAP, S_GAP = 10.0, 6.0
    _d, w_s = word.path("Mosaic", S_CAP)
    s_w = max(24.0, w_s)
    d_s, _ = word.path("Mosaic", S_CAP, (s_w - w_s) / 2, 24 + S_GAP)
    s_h = 24 + S_GAP + S_CAP
    files["mosaic-lockup-stacked.svg"] = svg(
        f"0 0 {f(s_w)} {f(s_h)}",
        "Mosaic",
        rects(tiles, SLATE_900, GREEN_700, dx=(s_w - 24) / 2)
        + f'<path fill="{SLATE_900}" d="{d_s}"/>',
    )

    # favicon: 16 px cut; follows the browser colour scheme
    fav_style = (
        "<style>.i{fill:#0f172a}.a{fill:#007a39}"
        "@media (prefers-color-scheme:dark){.i{fill:#f8fafc}.a{fill:#00a651}}</style>"
    )
    fav_body = (
        rects(favicon_tiles(), "I", "A")
        .replace('fill="I"', 'class="i"')
        .replace('fill="A"', 'class="a"')
    )
    files["favicon.svg"] = svg("0 0 16 16", "Mosaic", fav_body, fav_style)
    # static (no media query) source for the 16/32 px PNG fallbacks
    static_fav = svg("0 0 16 16", "Mosaic", rects(favicon_tiles(), SLATE_900, GREEN_700))

    # app icon: full-bleed slate square, reversed mark at 56 % (inside the maskable safe zone)
    k = 0.56
    off = 24 * (1 - k) / 2
    files["app-icon.svg"] = svg(
        "0 0 24 24",
        "Mosaic",
        f'<rect width="24" height="24" fill="{SLATE_900}"/>'
        + rects(tiles, SLATE_50, GREEN_500, off, off, k),
    )

    # OG image 1200x630: mark + wordmark + approved tagline on slate
    mk = 7.5  # mark 180 px
    mx, my = 120, 160
    d_og, _ = word.path("Mosaic", 96, mx + 24 * mk + 60, my + (24 * mk - 96) / 2)
    d_tag, _ = word_r.path(TAGLINE, 30, mx, my + 24 * mk + 80)
    d_syn, _ = word_r.path("Synthetic demo data", 17, mx, 630 - 80)
    og = (
        f'<rect width="1200" height="630" fill="{SLATE_900}"/>'
        + rects(tiles, SLATE_50, GREEN_500, mx, my, mk)
        + f'<path fill="{SLATE_50}" d="{d_og}"/><path fill="{SLATE_300}" d="{d_tag}"/>'
        + f'<path fill="{SLATE_400}" d="{d_syn}"/>'
    )
    og_svg = svg("0 0 1200 630", f"Mosaic: {TAGLINE}", og)

    for name, content in files.items():
        (PUB / name).write_text(content)
    # OG source is a build input only (bigger than the 4 KB SVG budget because of the outlined tagline)
    (DOCS / "tools" / "og-image.svg").write_text(og_svg)
    (DOCS / "tools" / "favicon-static.svg").write_text(static_fav)

    # header geometry for React
    geo = {
        "tiles": [
            {"x": t[0], "y": t[1], "w": t[2], "h": t[3], "r": t[4], "role": t[5]} for t in tiles
        ],
        "wordmark": d_h,
        "width": round(h_w, 2),
    }
    GEO_TS.write_text(
        "// Generated by docs/brand/tools/build_brand.py. Do not edit by hand.\n"
        "// Mosaic mark (24-unit grid) and the IBM Plex Sans SemiBold wordmark outline (SIL OFL 1.1).\n"
        'export type Tile = { x: number; y: number; w: number; h: number; r: number; role: "ink" | "acc" };\n'
        f"export const MARK_TILES: readonly Tile[] = {json.dumps(geo['tiles'])};\n"
        f"export const WORDMARK_PATH = {json.dumps(geo['wordmark'])};\n"
        f"export const LOCKUP_WIDTH = {geo['width']};\n"
    )

    # contrast (non-text graphics need >= 3:1, WCAG 2.1 SC 1.4.11; wordmark is text-as-logo, measured vs 4.5:1)
    pairs = {
        "ink #0f172a on white #ffffff": (SLATE_900, WHITE),
        "ink #0f172a on page #f8fafc": (SLATE_900, "#f8fafc"),
        "accent #007a39 on white #ffffff": (GREEN_700, WHITE),
        "accent #007a39 on page #f8fafc": (GREEN_700, "#f8fafc"),
        "accent #007a39 vs ink #0f172a (adjacent tiles)": (GREEN_700, SLATE_900),
        "reversed ink #f8fafc on #0f172a": (SLATE_50, SLATE_900),
        "reversed ink #f8fafc on dark page #0b1220": (SLATE_50, "#0b1220"),
        "accent #00a651 on #0f172a": (GREEN_500, SLATE_900),
        "accent #00a651 on dark page #0b1220": (GREEN_500, "#0b1220"),
        "accent #00a651 vs ink #f8fafc (adjacent tiles)": (GREEN_500, SLATE_50),
        "brand #00a651 on white (NOT for the mark on light)": (GREEN_500, WHITE),
        "black #000 on white": (BLACK, WHITE),
        "white #fff on #0f172a": (WHITE, SLATE_900),
        "OG tagline #cbd5e1 on #0f172a": (SLATE_300, SLATE_900),
        "OG label #94a3b8 on #0f172a": (SLATE_400, SLATE_900),
    }
    table = {k: contrast(*v) for k, v in pairs.items()}
    (DOCS / "contrast.json").write_text(json.dumps(table, indent=2) + "\n")

    bad = []
    for name in sorted(files):
        size = (PUB / name).stat().st_size
        flag = "" if size < MAX_SVG_BYTES else "  <-- over 4 KB"
        if flag:
            bad.append(name)
        print(f"{name:42s} {size:5d} B{flag}")
    for k2, v in table.items():
        print(f"  {v:5.2f}:1  {k2}")
    if bad:
        raise SystemExit(f"SVG over budget: {bad}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", required=True)
    build(ap.parse_args().fonts)
