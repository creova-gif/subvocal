# Design

<!-- impeccable:design-schema 1 -->

Visual world recorded from the Paper brand kit (12 pages, approved
board-by-board) and the shipped night console. Marketing and reading
surfaces sit on the light palette; instrument surfaces (console, proof,
capture views) stay night.

## World

An honest field instrument: mineral materials, measured typography, and
one signature motif — the EMG burst trace (baseline → attack → peak →
decay). Nothing glows, nothing floats; depth is a thin raise, never a
halo. Copy is terse and measured; the product refuses to guess, so the
page refuses to overclaim.

## Palette

Light (marketing, docs, legal — bone ground):

| token | value | role |
|---|---|---|
| `--bone` | `#ece8dc` | page ground |
| `--bone-raise` | `#f4f1e8` | cards, chrome |
| `--bone-line` | `#d6d0bf` | hairlines, borders |
| `--ink` | `#26302f` | weathered slate — body ink |
| `--ink-mute` | `#67706b` | secondary text |
| `--verdigris` | `#1f7a6a` | signal, links, primary action (darkened for AA on bone) |
| `--copper` | `#b06a28` | contact, secondary accent |
| `--oxide` | `#a8503a` | warn/destructive |

Night (instrument surfaces — console, proof):

| token | value |
|---|---|
| `--bg` | `#171c1e` |
| `--raise` | `#1f2528` |
| `--line` | `#2b3337` |
| `--mute` | `#8a9490` |
| `--ink` | `#f1eee7` |
| `--verdigris` | `#58b8a6` |
| `--copper` | `#d9a05f` |
| `--warn` | `#d97757` |

## Type

Four voices, fixed pairing:

- **Display — Zilla Slab** (600/700): headlines and large statements.
  Slab for measurement plates and stenciled field labels.
- **UI — Inter** (400/500/600): body, controls, navigation.
- **Data — IBM Plex Mono** (400/600): hashes, metrics, session ids,
  sequence numbers, code.
- **Margin — Caveat** (500): margin notes and annotations only, never
  body copy.

Scale: display 2.6–3.4rem/700 tight (-0.02em), section heads 1.3rem/600,
body 0.95rem/400 at ≤68ch, mono data 0.78–0.85rem.

## Signature motif

The burst trace: a horizontal EMG strip — quiet baseline, sudden
verdigris attack, peak, honest decay — rendered as bars or a polyline.
It anchors the landing hero and appears small wherever the product's
claim needs a mark. Motion grammar: attack fast (≈120ms), decay honest
(≈440ms), idle 0ms; motion means state change, nothing ambient.

## Components

From the kit's library (SV* components): primary button (verdigris
fill, square-ish 4px radius), field with mono label, stat/metric card,
CommandTag chip, ConfidenceBar, TraceStrip, alert (verdigris / copper /
oxide), toggle, MarginNote. Borders are hairlines on `--*-line`; cards
raise with `background: --*-raise`, radius 4–6px, no shadows on light
surfaces beyond a 1px border.

## Layout rules

- Marketing: max-width 1120px, generous section rhythm (4–6rem),
  hairline rules between sections, mono micro-labels for figures.
- Read surfaces: 68ch column, doc rails in mono, bone ground.
- Console stays night, full density, monospace-forward — it is an
  instrument, not a page.
- Footer: night strip on every page — product truth, links, chain
  status.
