# Subvocal — Ultra-Low-Power Silent-Speech EMG Wearable Interface — Product & Architecture Specification

**Slug:** `subvocal`  
**a16z 2027:** #18 (New ways to read brain signals), #46 (Voice makes a comeback)  
**YC Fit:** AI for the Air-Gapped Economy  
**License:** `open-core`

## 1. Primary Wedge
Lightweight jaw/neck EMG sensor patch plus quantized edge decoder turning mouthed, unvoiced words into text and agent commands—built for noisy factory floors, sterile clinics, security ops, and speech-impaired users.

## 2. Frontier Research (2025–2026)
2026 wearable EMG silent-speech research (arXiv:2603.02847) achieved 67.0%-73.0% accuracy after five fine-tuning rounds on ultra-low-power hardware, while heterogeneous EEG/EMG multi-task transfer learning reached 95.3% word accuracy in healthy participants and 54.5% in a speech-impaired patient (vs. 70.1% and 13.2% single-subject baselines).

## 3. Secondary Markets
- Assistive speech restoration (ALS, stroke, laryngectomy)
- Hands-free defense, aviation, and noisy-plant industrial communications
- Private silent consumer dictation in public spaces

## 4. Architecture & Commercial Split
- **Stack:** C++/Rust (BLE DSP capture, quantized ONNX decoder), Python (PyTorch multi-task transfer learning), mobile SDK.
- **Pricing:** Community (Apache-2.0); Developer SDK ($400/mo); Enterprise / MedTech OEM ($2,800/mo + per-seat)

| Subsystem | Open-Source / Base | Enterprise / Commercial (`/ee`) |
| :--- | :--- | :--- |
| **Signal Pipeline** | Open EMG preprocessing & baseline dataset loader | 5-round few-shot per-user calibration & drift compensation |
| **Decoder Core** | Baseline English silent-command classifier | Multilingual silent-speech transfer-learning models & quantized edge runtime |
| **OEM & Compliance** | Local SDK | HIPAA/accessibility enterprise SDK & hardened industrial headset integrations |
