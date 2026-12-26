# Commercial Extensions (`subvocal/ee`)

**Pricing:** Community (Apache-2.0); Developer SDK ($400/mo); Enterprise / MedTech OEM ($2,800/mo + per-seat)

Enterprise features for subvocal, gated behind license entitlements
(`ee/license.py`). `src/` must never import from this package — the
boundary is enforced by `tests/test_threat_model.py`.

| Module | Feature | Entitlement |
| :--- | :--- | :--- |
| `ee/license.py` | Offline HMAC license tokens, tiers, `require_feature` | — |
| `ee/packs.py` | `LanguagePack` multilingual command lexicons | `multilingual_decoders` (Developer+) |
| `ee/calibration.py` | 5-round per-user calibration & drift measurement | `calibrated_profiles` (Enterprise) |
| `ee/training.py` | Customer-data reuse gate (consent-scoped) | — (always-on control) |
| `ee/license_check.py` | Env-var gate (`SUBVOCAL_LICENSE_KEY`) for deployment binaries | — |

License tokens are `b64url(payload).hmac_sha256`; the vendor secret
comes from deployment configuration, never from this repo. Every `/ee`
mutation commits to the same hash-chained audit log as core actions.
