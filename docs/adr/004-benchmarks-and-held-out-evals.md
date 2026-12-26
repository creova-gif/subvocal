# ADR-004: Synthetic Benchmarks & Held-Out Evals

- **Status:** Accepted
- **Date:** 2026-12-26

## Context
Day 3 requires the frontier core and reproducible `benchmarks/` +
`evals/`. The evaluation methodology requires every result tagged
`synthetic | laboratory | pilot | production`; moat maturity gates
(M1 → M3) cannot advance without reproducible benchmark evidence. No
real biosignal or wearer data exists yet — so benchmarks must be
synthetic, honest about it, and byte-for-byte reproducible.

## Decision
- **`benchmarks/corpus.py`**: synthetic fixtures — a three-device
  enrolled fleet (factory/clinic/field), per-environment channel
  layouts, an OSS baseline English command lexicon, and four decoder-
  behavior profiles (`clean_commands`, `noisy_plant`, `sterile_round`,
  `degraded_signal`) simulating edge-decoder hypotheses across the
  confidence and coverage range. Signal windows are hash-referenced,
  matching the Day-1 privacy rule.
- **`benchmarks/run.py`**: drives the full Day-2 lifecycle per case and
  emits a canonical-JSON report — per-case metrics with utterance
  evidence, aggregate means, audit-chain length and head digest. The
  committed `report.json` is the regression oracle; a test fails if a
  fresh run's bytes differ.
- **`evals/suite.py`**: held-out cases on separate library keys
  (`eval/en-baseline-commands`) with expert-adjudicated `CommandKind`
  labels — including a labeled miss (`"help wanted sign on door"`,
  where the baseline's `help` → EMERGENCY first-token rule is expected
  to disagree with adjudication) so the suite demonstrably measures.
- **`evals/run.py`**: per-utterance expected/detected comparison →
  micro-averaged command-classification P/R/F1 (None counts as the
  "unclassified" label), accuracy, and exact-match rate. Fresh engine
  per case; committed `report.json` is likewise test-pinned.

## Consequences
- Reported numbers are honest: everything is `synthetic`-tagged, and
  accuracy claims require labeled ground truth — which only `evals/`
  supplies. Benchmark metrics are coverage aggregates, not accuracy.
- Any semantic change to the classifier or engine flips report bytes;
  reviewers see drift in the diff, not in a log somewhere.
- The suite's imperfect scores (accuracy 0.9, exact-match 0.75) are
  evidence the eval measures real disagreement, not a rubber stamp —
  a precondition for promoting `M1 → M2` honestly.
- Real-device captures, calibrated decoding, and pilot data replace
  profiles/labels as they arrive; the harness and oracle format stay.
