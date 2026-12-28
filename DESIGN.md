# Design

<!-- impeccable:design-schema 1 -->

Visual world from the Paper kit **"Subvocal — Brand Identity & Product
Kit"** (file `01MAVHXB0JEDJ3QPSMP575JVFR`, 12 pages Pa1–PaC) — the
authoritative reference. Tokens below are kit-exact; screens implement
kit artboards 06a (landing), 04a (console), 04d (proof of decode).
Marketing and reading surfaces sit on the light palette; instrument
surfaces (console, proof, capture views) stay night.

## World

An honest field instrument: mineral materials, measured typography, and
one signature motif — the EMG burst trace (baseline → attack → peak →
decay). Nothing glows, nothing floats; depth is a thin raise, never a
halo. Copy is terse and measured; the product refuses to guess, so the
page refuses to overclaim.

## Palette

Light (marketing, docs, legal — CSS `--s-*`, kit values):

| token | value | role |
|---|---|---|
| `--s-paper` | `#FCFBF8` | raised surface, cards |
| `--s-bone` | `#F1EEE7` | page ground |
| `--s-bone-deep` | `#E8E4DA` | quiet trace bars, recessed |
| `--s-line` | `#DCD8CD` | hairlines, borders |
| `--s-ink` | `#22272A` | body ink |
| `--s-ink-soft` | `#3D4447` | secondary ink |
| `--s-mute` | `#697076` | muted text |
| `--s-faint` | `#9EA39C` | labels, captions |
| `--s-verdigris` | `#1E7A6B` | signal, links |
| `--s-verdigris-deep` | `#14594D` | hover, pressed |
| `--s-verdigris-soft` | `#4E9E8F` | soft accent |
| `--s-copper` | `#B4713B` | secondary accent |
| `--s-copper-soft` | `#D09A6A` | soft copper |
| `--s-reagent` | `#2F8A4E` | ok / healthy |
| `--s-amber` | `#C78A1E` | flagged / watch |
| `--s-oxide` | `#A8432A` | warn / destructive |
| `--s-signal` | `#3E6D8E` | informational |

Night (instrument surfaces — bare CSS vars):

| token | value |
|---|---|
| `--bg` | `#151A1C` |
| `--raise` | `#1E2427` |
| `--line` | `#2E363A` |
| `--mute` | `#8A918F` |
| `--ink` | `#EFEDE6` |
| `--verdigris` | `#4E9E8F` |
| `--copper` | `#D09A6A` |
| `--warn` | `#D97757` |
| `--reagent` | `#2F8A4E` |

## Type

Four voices, fixed pairing (kit fonts):

- **Display — Archivo** (700/800): headlines, hero statements, stat
  numerals. Tight tracking (-0.02…-0.03em).
- **UI — Inter** (400/500/600): body, controls, navigation.
- **Data — JetBrains Mono** (400/600): hashes, metrics, session ids,
  sequence numbers, micro-labels (tracked uppercase).
- **Margin — Caveat** (500): margin notes and annotations only, never
  body copy.

Scale: hero display to 5.25rem/800, section heads 1.6rem/700,
body 0.95rem/400 at ≤68ch, mono data 0.66–0.85rem.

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
