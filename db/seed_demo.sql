-- Demo org scaffolding for local Postgres pilots (M2->M3).
-- tenants/wearers are provisioning data — the engine only ever sees
-- their ids; FK constraints make the org boundary real in the DB.
-- Command lexicons register via POST /v1/lexicons (platform assets).

INSERT INTO tenants (id, slug, display_name, created_at)
VALUES ('demo-tenant', 'demo', 'Demo Tenant', '2026-12-26T00:00:00Z')
ON CONFLICT (id) DO NOTHING;

INSERT INTO wearers (id, tenant_id, external_ref, display_name)
VALUES ('demo-wearer', 'demo-tenant', 'mrn-demo-1', 'Demo Wearer')
ON CONFLICT (id) DO NOTHING;

-- A demo patch so the seeded console can open sessions immediately.
INSERT INTO devices (id, tenant_id, serial, hardware_rev, firmware_version, site_label, enrolled_at)
VALUES ('demo-patch-01', 'demo-tenant', 'SV-P4-DEMO-0001', 'p4', '1.2.0', 'floor demo kit', '2026-12-26T00:00:00Z')
ON CONFLICT (id) DO NOTHING;

-- The baseline command lexicon as a platform asset — same vocabulary
-- the benchmark corpus uses, so decode works the moment the seed lands.
INSERT INTO command_lexicons (id, library_key, version, language, decoder_profile, commands, result_tag)
VALUES (
    'lex-bench-en-1', 'bench/en-baseline-commands', 1, 'en',
    'baseline_en_commands',
    '["acknowledge alert","confirm reading","status report","repeat last","go to bay 7","open checklist","emergency","dictate note"]'::jsonb,
    'synthetic'
)
ON CONFLICT (id) DO NOTHING;
