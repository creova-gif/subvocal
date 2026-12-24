# ADR-001: Core Architecture & Licensing Boundary for Subvocal

- **Status:** Accepted
- **Date:** 2026-12-24

## Context
`subvocal` starts as a greenfield build mapped to a16z Big Ideas 2027. It requires a clear licensing boundary, deterministic verification gates, and portable customer exports from Day 1.

## Decision
- **License model:** `open-core`
- **Target stack:** C++/Rust (BLE DSP capture, quantized ONNX decoder), Python (PyTorch multi-task transfer learning), mobile SDK
- Enforce strict separation between core runtime (`src/`) and commercial/enterprise features (`ee/` where applicable), verified by CI.

## Consequences
- Teams can run and test core logic locally without external credentials or proprietary dependencies.
- Enterprise deployments layer behind explicit configuration and license gates.
