---
name: Bug report
about: Something works incorrectly or fails
title: ''
labels: bug
assignees: ''
---

## What happened

## Expected behavior

## Reproduction

Steps, request, or test. Include the wire doc if it's an API issue.

## Surface

- [ ] engine / API (`src/`, `srv/`)
- [ ] persistence (`db/`, `srv/pgstore.py`)
- [ ] web tier (`web/`)
- [ ] ee boundary (`ee/`)
- [ ] benchmarks / evals

## Impact

Data loss? Integrity-signal? Cosmetic? (Note: audit-chain or
export-checksum failures are severity-critical — say so explicitly.)

## Environment

Commit SHA, store (memory / Postgres), auth on/off.
