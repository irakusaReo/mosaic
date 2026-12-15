# DIRA PRO → Mosaic mapping

Status: **Phase 0 draft, awaiting Andre's approval.** No app code has changed yet. The proposed tokens are in
[`docs/ux/dira-mock/tokens.proposed.css`](../ux/dira-mock/tokens.proposed.css); in Phase 1 they move into
`frontend/src/styles/tokens.css`.

## 1. Source used

| Priority | Source | Result (15 Dec 2026) |
|---|---|---|
| 1 | DIRA PRO Figma library, file key `kLbpBe3UA8fYnJZn93fa72` | **Not accessible.** Figma `create_session` refused: the connected account (View seat, "Andre Owano's team") has no access to the file. No node IDs could be read. |
| 2 | `docs/brand/dira-pro/` (tokens JSON, PDF, screenshots, fonts) | **Not present** in the repo or in Andre's local `docs/`. |
| 3 | Public web styling of https://www.safaricom.co.ke, Firecrawl `branding` scrape | **Used.** Values match those Andre observed on 14 Dec 2026. |

Every value from source 3 is labelled **[PW] public-web approximation, replace with DIRA PRO**. Other labels:
**[DER]** derived by Mosaic from a [PW] value (usually to pass WCAG 2.2 AA), **[EXT]** Mosaic extension with no source
equivalent, **[KEEP]** unchanged Mosaic token. When Figma access arrives, each [PW] row gets a Figma node ID and its
value is replaced; [DER] rows are re-derived from the new value and re-checked.

Raw scrape (source 3): primary `#2CB34A`, accent/link `#52B44B`, background `#F4F4F6`, text `#000000`, secondary
`#6C757D`, font Proxima Nova (headings ProximaNova-Bold), h1 40 px, h2 35 px, body 16 px, spacing base 4 px, card radius
10 px, primary button `#2CB34A` / white text / radius 20 px, secondary button white / `#2CB34A` text / radius 20 px,
input white / text `#333333` / border `#C3C3C5` / radius 0. Bootstrap-based site. No dark mode, no data-viz colours, no
semantic (success/warning/error) palette, no sidebar pattern.

## 2. Tokens

Contrast ratios are WCAG 2.x, computed with the relative-luminance formula (`docs/ux/dira-mock/contrast.py`).

### Colour primitives

| DIRA PRO token (assumed name) | Value | Label | Mosaic token | Used for |
|---|---|---|---|---|
| Primary green | `#2CB34A` | [PW] | `--ds-green-500` → `--brand` (both themes), `--accent` (dark) | Dark-mode buttons, links, focus, active bar; light-mode large decorative only |
| Accent / link green | `#52B44B` | [PW] | `--ds-green-450` | Not used in UI (2.63:1 on white); kept for reference |
| — | `#1D7731` | [DER] | `--ds-green-700` → `--accent`, `--link`, `--focus-ring`, `--logo-accent` (light) | Light-mode primary buttons (white text 5.62:1), links (5.12:1 on page), focus ring, active nav |
| — | `#185F27` | [DER] | `--ds-green-800` → `--accent-hover` (light) | Button hover (white text 7.76:1) |
| — | `#249A40` | [DER] | `--ds-green-600` → `--logo-accent` (dark) | Logo merged block on dark (3.48:1 vs light ink, 4.65:1 on surface) |
| — | `#E9F6EC` / `#1E3A26` | [DER] | `--ds-green-50` / `--ds-green-950` → `--nav-active-bg` | Active nav item tint (active text 5.05:1 / 11.32:1) |
| Background | `#F4F4F6` | [PW] | `--ds-grey-50` → `--surface-page` (light), `--text-primary` (dark) | Page background |
| Text primary | `#000000` | [PW] | `--ds-black` → `--text-primary` (light) | Body text (19.1:1 on page) |
| Text secondary | `#6C757D` | [PW] | `--ds-grey-600` | Not used for text (4.27:1 on page, fails 4.5) |
| — | `#5F676E` | [DER] | `--ds-grey-650` → `--text-secondary` | Secondary text (5.24:1 on page) |
| Input border | `#C3C3C5` | [PW] | `--ds-grey-300` | Decorative dividers only (1.76:1) |
| — | `#767C84` | [DER] | `--ds-grey-500` → `--border-strong` | Input and control borders (4.21:1, SC 1.4.11 needs 3:1) |
| Surface | `#FFFFFF` | [PW] | `--surface-1` | Cards, sidebar, inputs |

### Type

| DIRA PRO | Value | Label | Mosaic token | Note |
|---|---|---|---|---|
| Typeface | Proxima Nova | [PW] | `--font-sans` | **Not loaded.** Licensed font; no approved source yet. Fallback **Figtree** (OFL-1.1, `@fontsource/figtree` 5.3.1, weights 400/600/700, latin subset). Chosen as a geometric-humanist sans close in feel to Proxima Nova; **not metric-verified** (no Proxima Nova file to compare). Montserrat was the alternative; Figtree has a larger x-height and reads better at 12–14 px in tables. |
| Heading weight | Bold | [PW] | `--weight-bold: 700` | Was 650 |
| h1 | 40 px | [PW] | `--text-4xl` | Reserved for the Overview hero. Route h1s use `--text-3xl` |
| h2 | 35 px | [PW] | `--text-3xl` (35 px) | Route h1s (the app is denser than a marketing site) — [EXT] use |
| Body | 16 px | [PW] | `--text-md` | Unchanged |
| Small sizes 12/14/18/22/28 | — | [KEEP] | `--text-xs … --text-2xl` | |
| Tabular numerals | — | [KEEP] | `--font-numeric` | Every `<Figure>` |

### Spacing, radius, elevation, motion

| DIRA PRO | Value | Label | Mosaic token |
|---|---|---|---|
| Spacing base | 4 px | [PW] | `--space-1…8` (unchanged scale, already 4 px based) |
| Button radius | 20 px (pill) | [PW] | `--radius-button` |
| Card radius | 10 px | [PW] | `--radius-card` (was `--radius-lg`, same value) |
| Input radius | 0 | [PW] | `--radius-input` |
| Small radii | 4 / 8 px | [EXT] | `--radius-sm`, `--radius-md` (tooltips, chips, nav items, icon buttons) |
| Shadows | none on buttons/inputs | [PW] | `--shadow-2/3` kept for overlays only (tooltips, drawer, tablet overlay) — [EXT] |
| Motion | — | [KEEP] | `--duration-*`, `--ease-out`; zeroed under `prefers-reduced-motion` |

### Data-viz (kept separate from brand colours)

DIRA PRO data-viz colours: **not available** (not in source 3).

| Palette | Proposal | Label | Validation |
|---|---|---|---|
| Sequential (presence density, 5 classes) | Green ramp derived from `#2CB34A`'s OKLCH hue. Light `#86C38B #4BAC59 #049031 #067025 #06511A`; dark (selected, not flipped) `#195E27 #198332 #31A849 #6ACA76 #B1E8B5`. Labels on a class use `--on-seq-N` (black on the light classes, white on the dark ones) | [DER] | dataviz `validate_palette.js --ordinal`: light ALL PASS on white; dark ALL PASS on the final dark surface `#1A1D21` (the Phase 0 dark ramp was re-stepped for it) |
| Diverging (change) | **Keep** blue ↔ red with grey midpoint | [KEEP] | A green arm would collide with the green sequential ramp and with red–green colour blindness. Already validated (docs/evidence/P10-palettes.txt) |
| Status (good/warning/serious/critical) | **Keep** current values | [KEEP] [EXT] | DIRA semantic colours unknown. Replace only with DIRA's own once readable |
| Privacy states (merged hatch, suppressed grey, restricted amber) | **Keep** | [EXT] | Not a DIRA concept |

## 3. Components

| DIRA PRO component | Source | Mosaic component (Phase 1, `src/components/ds/`) | Where used |
|---|---|---|---|
| Primary button | [PW] fill green, white text, 20 px radius | `<Button variant="primary">` (`--accent` fill) — built | Verify chain, Ask submit, Twin run, Report print |
| Secondary button | [PW] white, green text, 20 px radius | `<Button variant="secondary">` (green outline added: [DER], a white-on-white button has no boundary) — built; also `quiet` and `<IconButton>` | Downloads, Example sites, quiet actions |
| Input | [PW] white, square, `#C3C3C5` border | Native `input`/`select` restyled in CSS (square, `--border-strong` [DER], 44 px min height); no wrapper component needed | Ask box, unit picker, Twin forms, catalogue filters |
| Card | [PW] 10 px radius | `<Card>` / `.ds-card` — built | Tiles, trust cards, start cards, latest releases |
| Navigation / sidebar | **gap** | `<Sidebar>` [EXT], see §5 | App shell |
| Tabs / segmented | **gap** | Existing segmented control restyled [EXT]: pill-shaped (matches button radius), active = `--nav-active-bg` tint + bold | Map layers, Twin scenarios, Forecast toggles |
| Table | **gap** | Existing tables kept, tokens only [EXT]: hairline rows, tabular numerals, `.table-scroll` | Catalogue, audit log, flows matrix list |
| Alert / banner | **gap** | `<Badge tone>` [EXT] (neutral, good, warn, restricted, dp, alert) + existing notices on status tokens | Alert feed, server status, refusals |
| Modal / drawer | **gap** | Existing `<Drawer>` restyled, close is an `<IconButton>` [EXT] | Release details |
| Tooltip | **gap** | `<Tooltip>` [EXT] — built: inverse surface, 4 px radius, hover and focus, Esc hides it | `<Figure>`, `<Term>`, sidebar rail |
| Charts | **gap** | Recharts wrappers keep the dataviz rules; colours from data tokens only | Forecasts, Twin bands, gauges |
| Icons | **gap** | **Lucide** (`lucide-react`, ISC), 20 px, stroke 1.75, `currentColor` | Sidebar, buttons |

## 4. Gaps and proposed extensions

1. **Everything Figma would give us**: named tokens, components, icons, dark mode, semantic colours, data-viz colours.
   All rows above marked [PW]/[EXT] are provisional until Figma access works.
2. **Map legends** [EXT]: card style (10 px radius, `--surface-1`, `--shadow-2`), title + unit, ramp swatches with 2 px
   gaps, source line ("Source: MOS-… · Synthetic demo data").
3. **Uncertainty bands** [EXT]: band fill = the series colour at 20 % opacity plus a dashed edge, never a brand green.
4. **Privacy states** [EXT]: merged hatch, suppressed "<20" grey, restricted amber lock. Unchanged; not brand colours.
5. **Sidebar** [EXT]: see §5.
6. **Dark mode** [EXT]: neutral greys (`#111418`, `#1A1D21`, `#24282D`) to match the brand's neutral greys, instead of slate.
7. **Hard-coded styling** (done in Phase 1): literal colours in TS (map layers, charts) now read tokens through
   `cssVar()` with no hex fallback. `src/styles/styling.test.ts` fails on any colour literal, literal font size, weight,
   family, radius, margin, padding, gap or inset outside `tokens.css`, in CSS and in `style={{}}`.
8. **Static brand files** (`frontend/public/brand/*.svg`, favicon) still carry BRAND.md's own green `#007A39`. They are
   files, not themed UI, so tokens cannot reach them; swap them when DIRA PRO's real values arrive.

## 5. Sidebar (Mosaic extension)

DIRA PRO's navigation pattern is unknown, so this is an extension built only from the tokens above.
Mock: [`docs/ux/dira-mock/sidebar-mock.html`](../ux/dira-mock/sidebar-mock.html), screenshots in `docs/ux/dira-mock/shots/`.

- Widths: 248 px expanded, 68 px rail (`--sidebar-w`, `--sidebar-w-rail`). Surface `--surface-1`, hairline right border.
- Logo: full lockup expanded, mark only on the rail; links to Overview with the name "Mosaic home".
- Groups from UX-04 with small uppercase labels; on the rail each label becomes a 1 px divider, and the active group's
  divider turns 2 px `--accent` (so the parent group shows even when collapsed). Expanded: the active group's label is green.
- Active item: `--nav-active-bg` tint, 4 px `--accent` bar on the left edge, bold `--nav-active-text`, plus `aria-current="page"`.
  Colour is never the only cue (tint + bar + weight).
- Bottom: LLM mode (from `/health` `llm_mode`: "Extractive" or "Local LLM"), theme toggle, collapse toggle (`[` shortcut while
  focus is in the sidebar, D-8; shown as a `<kbd>` and in the tooltip).
- Rail tooltips show on hover and keyboard focus. Icons keep `aria-label`.
- Tablet 768–1023 px: rail by default; expands as an overlay with `--shadow-3`, content does not move.
- Mobile < 768 px: top bar (logo + Menu), drawer from the left at min(85vw, 248 px) with a 50 % black scrim; focus trapped, the
  top bar and page are `inert` while it is open, Esc / scrim / route change closes, focus returns to Menu.
- The "Synthetic demo data" banner sits in the content column, sticky at its top, never in the sidebar.

## 6. Deviations (accessibility and guardrails win)

| # | DIRA PRO (public web) | Problem | Mosaic deviation |
|---|---|---|---|
| D-1 | White text on `#2CB34A` buttons | 2.74:1, fails 4.5:1 (SC 1.4.3) | Light mode: `#1D7731` fill (5.62:1). Dark mode: `#2CB34A` fill with black text (7.65:1) |
| D-2 | `#2CB34A` / `#52B44B` links and indicators on white | 2.74 / 2.63:1, fail text (1.4.3) and non-text 3:1 (1.4.11) | `#1D7731` for links, focus ring and active indicators in light mode |
| D-3 | Secondary text `#6C757D` on `#F4F4F6` | 4.27:1 | `#5F676E` (5.24:1) |
| D-4 | Input border `#C3C3C5` | 1.76:1, fails 1.4.11 | `#767C84` (4.21:1) |
| D-5 | Secondary button: white fill, no border | No visible boundary on white cards | 1 px `--accent` border |
| D-6 | Logo accent in dark mode with `#2CB34A` | 2.62:1 against the light tiles, below BRAND.md's 3:1 rule | `#249A40` for the merged block on dark |
| D-7 | Proxima Nova | Licensed, no approved source | Figtree until a licensed kit or files are provided |
| D-8 | (Mosaic brief) "[" toggles the sidebar | A bare character shortcut active everywhere fails WCAG 2.1.4 | "[" works only while focus is inside the sidebar (the tooltip and `aria-keyshortcuts` still announce it) |
| D-9 | (Mosaic) rail tooltips | Must be hoverable and stay put (WCAG 1.4.13) | Tooltip takes pointer events, bridges the gap to its trigger, follows the trigger after the width change, and closes on Esc |

## 7. Safaricom name and logo

DIRA PRO's guidance on co-branding is not available, so **no "A Safaricom concept" line and no Safaricom logo** are
shown. Mosaic keeps its own name and logo (only the merged block's colour token changes). Awaiting Andre's decision.

## 8. Confidentiality

Nothing from DIRA PRO (Figma exports, PDFs, fonts) is committed. Only derived tokens are. The Figtree font is OFL-1.1 from
npm and Lucide is ISC; both are safe for a public repo.

## 9. Phase 1–2 notes

- **Routes.** Every route uses the DS components. Flows and About needed only token changes (no buttons, badges or cards).
- **Map redraw after the sidebar moves.** Maps call `map.resize()` on the `mosaic:layoutchange` event, fired when the
  sidebar's width transition ends (or at once under reduced motion). Finding: MapLibre 6's own `trackResize` observer
  already redraws on container size changes; the e2e test (`e2e/sidebar.spec.ts`) passed with the hook removed. The
  hook stays as a second line of defence; it costs one extra `resize()` per toggle.
- **Twin map readiness.** `data-ready` on the Twin map now waits for its unit layers to draw (`idle`), not just the
  style `load`. A click straight after `load` could miss (same race on main; seen only with a fast basemap response).
- **Validation** (sandbox, 15 Dec 2026; code-review fixes D-8, D-9 and the inert drawer included): axe on every route at 1440/1024/390 px in both themes, 0 serious or critical;
  sidebar e2e in expanded, rail, tablet overlay and mobile drawer modes; `make verify` green. Results, Lighthouse and
  screenshots: `docs/ux/compare-dira.html` and `docs/ux/after-dira/`.
