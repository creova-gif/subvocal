# ADR-003: Deterministic Engine & Hash-Chained Audit Trail

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Day 2 requires the primary execution engine and an audit trail. The
threat model demands deterministic verification gates on high-stakes
actions and strict tenant/device isolation; the process-power moat
depends on deterministic domain execution and verified failure
handling; decode results must be reproducible so benchmark claims
(synthetic → pilot → production) survive scrutiny.

## Decision
- **`src/engine.py`**: in-memory deterministic state machine —
  `enroll_device → open_session → close_session → decode`. No I/O, no
  clock, no randomness: all timestamps and actor ids are
  caller-supplied.
- **Content-derived ids**: `stable_id(prefix, *parts)` =
  `sha256(parts)[:16]`. Identical inputs reproduce identical state;
  collisions surface as explicit duplicate-session errors rather than
  silent overwrites.
- **Lifecycle enforcement**: devices dedupe by id and `serial`;
  lexicons by id and `(library_key, version)`; sessions open only
  against an enrolled device owned by the caller's tenant; close only
  while `CAPTURING` with ≥1 signal window whose channel count fits the
  channel layout; decode only while `CLOSED`. Illegal transitions raise
  `EngineError` and never mutate — rejected decode hypotheses commit
  no partial utterances.
- **Baseline command classifier** (deterministic): first-token table —
  `emergency|mayday|sos|help` → EMERGENCY, navigation verbs →
  NAVIGATE, acknowledge tokens → ACKNOWLEDGE, query tokens → QUERY,
  dictate tokens → DICTATE, else `None`. Learned classification is the
  Day-3/ee layer; this baseline is the honest OSS floor.
- **Metrics** on `DecodeReport`: `utterance_count`, `mean_confidence`,
  `command_coverage`, `lexicon_coverage` — aggregates with utterance-id
  evidence, not accuracy claims. Accuracy numbers require labeled
  ground truth and land with `evals/` (Day 3).
- **`src/audit.py`**: append-only hash-chained log. Each event's digest
  commits to its fields plus the previous digest (genesis = 64 zeros);
  `verify()` detects forged, dropped, or reordered events; `to_bytes`/
  `from_bytes` give a portable, self-verifying export.

## Consequences
- Same inputs → same ids, same metrics, same audit digests: the whole
  run is replayable, which is what makes eval claims gradeable.
- The engine is persistence-agnostic; a durable store lands as an
  adapter without touching decode semantics.
- The classifier is deliberately crude (token table). Semantic
  decoding — quantized ONNX transfer models, per-user calibration —
  belongs to the frontier layer and must stay behind deterministic
  gates for high-stakes actions.
