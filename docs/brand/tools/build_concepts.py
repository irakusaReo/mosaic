# ruff: noqa: E501, RUF001  (generator: long inline HTML/SVG templates; the multiplication sign is UI copy)
"""Build the Step 2 brand concept SVGs and docs/brand/concepts.html.

Marks are hand-placed geometry on a 24-unit grid (viewBox 0 0 24 24).
Wordmarks are outlined from OFL fonts (fontsource npm packages) so no SVG
depends on an external font.

Usage (from repo root):
    python docs/brand/tools/build_concepts.py --fonts /path/to/unpacked/fontsource
where --fonts holds fontsource-ibm-plex-sans-*/, fontsource-manrope-*/ and
fontsource-source-serif-4-*/ (each from `npm pack @fontsource/<name>`).
Needs: fonttools, brotli.
"""

from __future__ import annotations

import argparse
import glob
import html
import os
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

OUT = Path(__file__).resolve().parents[1]  # docs/brand

# palette (existing tokens; see frontend/src/styles/tokens.css)
LIGHT_BG = "#ffffff"
DARK_BG = "#0f172a"
INK_LIGHT = "#0f172a"  # slate-900
INK_DARK = "#e2e8f0"  # slate-200
ACC_LIGHT = "#007a39"  # --accent (light)
ACC_DARK = "#00a651"  # --brand / --accent (dark)


def f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def rect(x, y, w, h, r, cls):
    return f'<rect class="{cls}" x="{f(x)}" y="{f(y)}" width="{f(w)}" height="{f(h)}" rx="{f(r)}"/>'


def circle(cx, cy, r, cls):
    return f'<circle class="{cls}" cx="{f(cx)}" cy="{f(cy)}" r="{f(r)}"/>'


# ---------------------------------------------------------------------------
# Concept A: "Merged Field"  (aggregation + privacy by design)
# 3x3 field, pitch 8.25 (tile 7, gap 1.5). Four small cells merge into one
# block (small-area merging); single tiles shrink slightly towards the edge
# (noise: no single tile is the reference size).
def mark_a():
    t, g = 7.0, 1.5
    p = t + g
    els = []
    # merged 2x2 block, bottom-left
    els.append(rect(0, p, 2 * t + g, 2 * t + g, 2.25, "acc"))
    # singles: top row and right column, each inset by a small, fixed "noise"
    singles = [((0, 0), 0.0), ((1, 0), 0.35), ((2, 0), 0.9), ((2, 1), 0.5), ((2, 2), 0.2)]
    for (cx, cy), inset in singles:
        s = t - 2 * inset
        els.append(rect(cx * p + inset, cy * p + inset, s, s, 1.6, "ink"))
    return els


# ---------------------------------------------------------------------------
# Concept B: "Tile M"  (aggregation + place)
# 5x5 tile field (tile 4, gap 1). Columns hang from a shared baseline at the
# top with heights 5-3-2-3-5, so the tiles read as an M and as a skyline of
# counts. The last tile of each inner column is softened (smaller), a nod to
# noise at the edge of every estimate.
def mark_b():
    t, g = 4.0, 1.0
    p = t + g
    heights = [5, 2, 3, 2, 5]
    els = []
    for c, h in enumerate(heights):
        for r in range(h):
            soft = (r == h - 1) and c in (1, 2, 3)
            inset = 0.35 if soft else 0.0
            cls = "acc" if c == 2 else "ink"
            s = t - 2 * inset
            els.append(rect(c * p + inset, r * p + inset, s, s, 1.0, cls))
    return els


# ---------------------------------------------------------------------------
# Concept C: "Confluence"  (aggregation + movement + privacy)
# Four rows read left to right: scattered individual signals (small dots,
# slightly jittered) gain size and lose position until they merge into one
# solid column. Signals move into a pattern; the person drops out.
def mark_c():
    els = []
    rows = [3, 9, 15, 21]
    jitter = [0.6, -0.5, 0.4, -0.6]
    for i, cy in enumerate(rows):
        els.append(circle(2.0, cy + jitter[i] * 0.8, 1.25, "ink"))  # individual
        els.append(rect(6.0, cy - 1.9, 3.8, 3.8, 1.1, "ink"))
        els.append(rect(11.6, cy - 2.4, 4.8, 4.8, 1.2, "ink"))
    els.append(rect(18.2, 0.5, 5.8, 23.0, 1.8, "acc"))  # the merged aggregate
    return els


CONCEPTS = [
    {
        "id": "a",
        "name": "Merged Field",
        "ideas": "Aggregation + Privacy by design",
        "font": ("IBM Plex Sans", "SemiBold 600", "ibm-plex-sans", 600),
        "mark": mark_a,
        "rationale": (
            "A field of tiles where four small cells have been merged into one larger block, "
            "exactly as Mosaic merges small areas upward before noise is added. The remaining "
            "single tiles are each very slightly different in size, so no tile is the reference "
            "and none stands out: the eye reads the field, not the cell. Calm, square, quietly "
            "irregular; the accent sits only on the merged block, which is where the insight is."
        ),
    },
    {
        "id": "b",
        "name": "Tile M",
        "ideas": "Aggregation + Place",
        "font": ("Manrope", "SemiBold 600", "manrope", 600),
        "mark": mark_b,
        "rationale": (
            "A five-by-five grid, of which 17 tiles are filled: columns hang from a shared "
            "top line at heights 5-2-3-2-5, so the whole reads as an M and also as a row of "
            "counts by area, like a skyline of places. The lowest tile of each inner column is "
            "very slightly softened, the visual equivalent of an error bar. The centre column carries the "
            "accent: one area, shown only as part of the whole. Monogram-led, so it works as an "
            "app icon with no wordmark."
        ),
    },
    {
        "id": "c",
        "name": "Confluence",
        "ideas": "Aggregation + Movement + Privacy by design",
        "font": ("Source Serif 4", "SemiBold 600", "source-serif-4", 600),
        "mark": mark_c,
        "rationale": (
            "Read left to right: small, slightly scattered dots (individual signals) grow into "
            "tiles and lose their exact position, then merge into one solid column, the "
            "release. It shows movement (flows into a place) and the privacy promise in one "
            "gesture: the pattern survives, the person drops out. Paired with an editorial serif "
            "for a public-interest, report-like voice."
        ),
    },
]


# ---------------------------------------------------------------------------
def paint(body: str, ink: str, acc: str) -> str:
    # fills as attributes, not <style>: inline SVGs share one CSS scope in HTML
    return body.replace('class="ink"', f'fill="{ink}"').replace('class="acc"', f'fill="{acc}"')


def svg_mark(c, ink, acc, title=None, bg=None):
    title = title or f"Mosaic mark, concept {c['id'].upper()}: {c['name']}"
    style = ""
    bgrect = f'<rect width="24" height="24" fill="{bg}"/>' if bg else ""
    body = paint("".join(c["mark"]()), ink, acc)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" role="img">'
        f"<title>{html.escape(title)}</title>{style}{bgrect}{body}</svg>"
    )


def find_font(fontdir: str, slug: str, weight: int) -> str:
    pat = os.path.join(
        fontdir, f"fontsource-{slug}-*", "package", "files", f"{slug}-latin-{weight}-normal.woff"
    )
    hits = glob.glob(pat)
    if not hits:
        raise SystemExit(f"font not found: {pat}")
    return hits[0]


def word_path(fontfile: str, text: str, cap_target: float):
    """Outline `text`; scale so cap height == cap_target units. Returns (d, width, cap)."""
    font = TTFont(fontfile)
    gs = font.getGlyphSet()
    cmap = font.getBestCmap()
    upm = font["head"].unitsPerEm
    cap = getattr(font["OS/2"], "sCapHeight", 0) or upm * 0.7
    k = cap_target / cap
    hmtx = font["hmtx"]
    pen = SVGPathPen(gs, ntos=lambda v: f(v))
    x = 0.0
    kern = {}
    for ch in text:
        gname = cmap[ord(ch)]
        tp = TransformPen(pen, (k, 0, 0, -k, x * k, cap_target))
        gs[gname].draw(tp)
        x += hmtx[gname][0] + kern.get(ch, 0)
    return pen.getCommands(), x * k


def svg_lockup(c, fontdir, ink, acc, title=None):
    _name, _wl, slug, weight = c["font"]
    mark = "".join(c["mark"]())
    cap = 13.0  # wordmark cap height vs a 24-unit mark
    d, w = word_path(find_font(fontdir, slug, weight), "Mosaic", cap)
    gap = 8.0
    ty = (24 - cap) / 2
    total = 24 + gap + w
    title = title or f"Mosaic logo, concept {c['id'].upper()}: {c['name']}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {f(total)} 24" role="img">'
        f"<title>{html.escape(title)}</title>"
        f"{paint(mark, ink, acc)}"
        f'<path fill="{ink}" transform="translate({f(24 + gap)} {f(ty)})" d="{d}"/></svg>'
    )


def variants():
    return [
        ("Colour on light", LIGHT_BG, INK_LIGHT, ACC_LIGHT),
        ("Colour on dark", DARK_BG, INK_DARK, ACC_DARK),
        ("Mono (black)", LIGHT_BG, "#000000", "#000000"),
        ("Reversed (white)", DARK_BG, "#ffffff", "#ffffff"),
    ]


def build(fontdir: str):
    cdir = OUT / "concepts"
    cdir.mkdir(parents=True, exist_ok=True)
    sizes = [16, 32, 64, 256]
    cards = []
    for c in CONCEPTS:
        mark_svg = svg_mark(c, INK_LIGHT, ACC_LIGHT)
        lock_svg = svg_lockup(c, fontdir, INK_LIGHT, ACC_LIGHT)
        (cdir / f"concept-{c['id']}-mark.svg").write_text(mark_svg)
        (cdir / f"concept-{c['id']}-lockup.svg").write_text(lock_svg)
        rows = []
        for label, bg, ink, acc in variants():
            cells = "".join(
                f'<figure class="sz" style="--s:{s}px">{svg_mark(c, ink, acc)}'
                f"<figcaption>{s}</figcaption></figure>"
                for s in sizes
            )
            raster = svg_mark(c, ink, acc, bg=bg)
            rows.append(
                f'<div class="strip" style="background:{bg};color:{ink}">'
                f'<p class="lbl">{label}</p><div class="sizes">{cells}'
                f'<figure class="px"><canvas data-svg="{html.escape(raster)}" width="16" height="16"></canvas>'
                f"<figcaption>true 16 px, ×4</figcaption></figure></div></div>"
            )
        lockups = "".join(
            f'<div class="lock" style="background:{bg}">{svg_lockup(c, fontdir, ink, acc)}</div>'
            for _l, bg, ink, acc in variants()
        )
        name, wl, _slug, _w = c["font"]
        kb = len(mark_svg.encode()) / 1024
        kb2 = len(lock_svg.encode()) / 1024
        cards.append(
            f'<section class="card"><h2><span>{c["id"].upper()}</span> {c["name"]}</h2>'
            f'<p class="ideas">{c["ideas"]}</p><p>{c["rationale"]}</p>'
            f'<p class="meta">Wordmark: {name} {wl} (SIL Open Font License 1.1), outlined to paths. '
            f"Mark SVG {kb:.1f} KB, lockup SVG {kb2:.1f} KB.</p>"
            f"{''.join(rows)}<h3>Horizontal lockup</h3>{lockups}</section>"
        )

    page = f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mosaic brand: concept directions</title>
<style>
:root{{font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;color:#0f172a;background:#f8fafc}}
body{{margin:0;padding:32px}}
header{{max-width:1500px;margin:0 auto 24px}}
header h1{{font-size:28px;margin:0 0 6px}} header p{{margin:0;color:#475569;max-width:80ch}}
.grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:20px;max-width:1500px;margin:0 auto}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:20px;min-width:0}}
.card h2{{margin:0;font-size:22px}} .card h2 span{{color:#64748b;font-weight:500;margin-right:4px}}
.ideas{{margin:4px 0 8px;color:#007a39;font-weight:600;font-size:14px}}
.card p{{font-size:14px;line-height:1.5}} .meta{{color:#475569}}
h3{{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:#475569;margin:16px 0 8px}}
.strip{{border-radius:8px;padding:10px 12px;margin:8px 0;border:1px solid #e2e8f0}}
.lbl{{margin:0 0 6px!important;font-size:12px!important;opacity:.85}}
.sizes{{display:flex;align-items:flex-end;gap:14px;flex-wrap:wrap}}
.sz,.px{{margin:0;display:flex;flex-direction:column;align-items:center;gap:4px}}
.sz svg{{width:var(--s);height:var(--s);display:block}}
.sz:nth-child(4) svg{{width:min(256px,100%);height:auto}}
figcaption{{font-size:11px;opacity:.75}}
.px canvas{{width:64px;height:64px;image-rendering:pixelated;display:block}}
.lock{{border-radius:8px;padding:16px;margin:8px 0;border:1px solid #e2e8f0}}
.lock svg{{height:40px;width:auto;display:block}}
footer{{max-width:1500px;margin:24px auto 0;color:#475569;font-size:13px}}
</style></head><body>
<header><h1>Mosaic: three concept directions</h1>
<p>Step 2 checkpoint. Each mark is hand-coded on a 24-unit grid; sizes are CSS pixels, plus a true 16&nbsp;px raster (drawn to a 16×16 canvas, enlarged ×4 without smoothing) to judge the favicon honestly. Synthetic demo data project; brand work only.</p></header>
<main class="grid">{"".join(cards)}</main>
<footer>Colour: ink #0f172a / #e2e8f0, accent #007a39 on light and #00a651 on dark (existing tokens). Mono: #000 on white; reversed: #fff on #0f172a.</footer>
<script>
document.querySelectorAll("canvas[data-svg]").forEach(function (cv) {{
  var img = new Image();
  img.onload = function () {{ cv.getContext("2d").drawImage(img, 0, 0, 16, 16); }};
  img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(cv.dataset.svg);
}});
</script>
</body></html>"""
    (OUT / "concepts.html").write_text(page)
    print("wrote", OUT / "concepts.html")
    for p in sorted(cdir.glob("*.svg")):
        print(f"{p.name}: {p.stat().st_size} bytes")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fonts", required=True)
    build(ap.parse_args().fonts)
