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
