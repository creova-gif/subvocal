-- Rollback for 0001_initial_schema.sql — full teardown.
-- Children first (FK order); schema_migrations drops last so the
-- ledger outlives every table it recorded.
DROP TABLE IF EXISTS decoder_metrics;
DROP TABLE IF EXISTS decode_reports;
DROP TABLE IF EXISTS utterances;
DROP TABLE IF EXISTS signal_refs;
DROP TABLE IF EXISTS channel_specs;
DROP TABLE IF EXISTS calibration_rounds;
DROP TABLE IF EXISTS capture_sessions;
DROP TABLE IF EXISTS devices;
DROP TABLE IF EXISTS wearers;
DROP TABLE IF EXISTS command_lexicons;
DROP TABLE IF EXISTS audit_events;
DROP TABLE IF EXISTS tenants;
DROP TABLE IF EXISTS schema_migrations;
