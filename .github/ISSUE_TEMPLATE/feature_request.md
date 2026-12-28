---
name: Feature request
about: New capability or surface
title: ''
labels: enhancement
assignees: ''
---

## Problem

What user outcome is missing? (Field operator, org admin, partner
auditor — say who.)

## Proposal

## Moat check

Does it strengthen a moat in `docs/strategy/moat_register.yaml`
(M0–M6), and does it keep customer data portable? The product
answer matters as much as the code answer.

## Contract impact

New/changed wire fields → `src/schemas.py` + web contract tests
+ API_REFERENCE. New persistence → paired migration (up + down).
New decision → ADR.
