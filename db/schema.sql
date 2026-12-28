-- Subvocal — PostgreSQL 16 schema (pilot persistence layer).
-- Mirrors src/schemas.py; tests/test_db_schema.py enforces parity.
-- Tenants own their rows; command_lexicons are platform assets (no tenant).
-- ISO-8601 timestamps are stored as text: audit digests and export
-- checksums commit to the wire string, so values must round-trip
-- byte-exact (timestamptz would normalize "...Z" to "+00:00").
CREATE TABLE IF NOT EXISTS tenants (
    id           text PRIMARY KEY,
    slug         text NOT NULL UNIQUE,
    display_name text NOT NULL,
    created_at   text NOT NULL
);

CREATE TABLE IF NOT EXISTS devices (
    id               text PRIMARY KEY,
    tenant_id        text NOT NULL REFERENCES tenants(id),
    serial           text NOT NULL UNIQUE,
    hardware_rev     text NOT NULL,
    firmware_version text NOT NULL,
    site_label       text NOT NULL,
    enrolled_at      text NOT NULL
);
CREATE INDEX IF NOT EXISTS devices_tenant_idx ON devices (tenant_id);

CREATE TABLE IF NOT EXISTS wearers (
    id           text PRIMARY KEY,
    tenant_id    text NOT NULL REFERENCES tenants(id),
    external_ref text NOT NULL,
    display_name text NOT NULL
);
CREATE INDEX IF NOT EXISTS wearers_tenant_idx ON wearers (tenant_id);

-- Platform asset (proprietary-resources moat): no tenant_id.
CREATE TABLE IF NOT EXISTS command_lexicons (
    id              text PRIMARY KEY,
    library_key     text NOT NULL,
    version         integer NOT NULL CHECK (version >= 1),
    language        text NOT NULL,
    decoder_profile text NOT NULL,
    commands        jsonb NOT NULL,
    result_tag      text NOT NULL,
    UNIQUE (library_key, version)
);

CREATE TABLE IF NOT EXISTS capture_sessions (
    id          text PRIMARY KEY,
    tenant_id   text NOT NULL REFERENCES tenants(id),
    device_id   text NOT NULL REFERENCES devices(id),
    wearer_id   text NOT NULL REFERENCES wearers(id),
    environment text NOT NULL,
    status      text NOT NULL,
    started_at  text NOT NULL,
    ended_at    text NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS capture_sessions_tenant_idx ON capture_sessions (tenant_id);
CREATE INDEX IF NOT EXISTS capture_sessions_device_idx ON capture_sessions (device_id);

-- Electrode layout is a child table: one row per channel, ordinal order.
CREATE TABLE IF NOT EXISTS channel_specs (
    session_id     text NOT NULL REFERENCES capture_sessions(id) ON DELETE CASCADE,
    ordinal        integer NOT NULL,
    site           text NOT NULL,
    gain           double precision NOT NULL CHECK (gain > 0),
    sample_rate_hz integer NOT NULL CHECK (sample_rate_hz BETWEEN 250 AND 8192),
    PRIMARY KEY (session_id, ordinal)
);

-- Raw biosignal is never stored: hash-referenced windows only
-- (THREAT_MODEL / ADR-002 payload_hash rule for EMG frames).
CREATE TABLE IF NOT EXISTS signal_refs (
    session_id     text NOT NULL REFERENCES capture_sessions(id) ON DELETE CASCADE,
    ordinal        integer NOT NULL,
    start_ms       bigint NOT NULL CHECK (start_ms >= 0),
    end_ms         bigint NOT NULL CHECK (end_ms > start_ms),
    signal_hash    text NOT NULL,
    channel_count  integer NOT NULL CHECK (channel_count >= 1),
    PRIMARY KEY (session_id, ordinal)
);

CREATE TABLE IF NOT EXISTS utterances (
    id          text PRIMARY KEY,
    tenant_id   text NOT NULL REFERENCES tenants(id),
    session_id  text NOT NULL REFERENCES capture_sessions(id),
    start_ms    bigint NOT NULL CHECK (start_ms >= 0),
    end_ms      bigint NOT NULL CHECK (end_ms > start_ms),
    transcript  text NOT NULL,
    confidence  double precision NOT NULL,
    command     text,
    created_at  text NOT NULL
);
CREATE INDEX IF NOT EXISTS utterances_tenant_idx ON utterances (tenant_id);
CREATE INDEX IF NOT EXISTS utterances_session_idx ON utterances (session_id);

CREATE TABLE IF NOT EXISTS decode_reports (
    id              text PRIMARY KEY,
    tenant_id       text NOT NULL REFERENCES tenants(id),
    session_id      text NOT NULL REFERENCES capture_sessions(id),
    decoder_profile text NOT NULL,
    model_version   text NOT NULL,
    result_tag      text NOT NULL,
    created_at      text NOT NULL
);
CREATE INDEX IF NOT EXISTS decode_reports_tenant_idx ON decode_reports (tenant_id);

-- Metric rows carry an ordinal to preserve tuple ordering; names are
-- unique per report (schema rule in DecodeReport).
CREATE TABLE IF NOT EXISTS decoder_metrics (
    report_id text NOT NULL REFERENCES decode_reports(id) ON DELETE CASCADE,
    ordinal   integer NOT NULL,
    name      text NOT NULL,
    value     double precision NOT NULL,
    evidence  jsonb NOT NULL DEFAULT '[]',
    PRIMARY KEY (report_id, name)
);

-- Per-user calibration rounds (ADR-005 ee boundary): labeled decode
-- rounds persisted so ee.calibration.calibrate runs over durable data.
-- session_id is provenance and supplies the tenant/wearer binding;
-- (wearer_id, ordinal) is the round's identity in the wearer's 5-round
-- set. Upsert = latest write wins; the audit chain attests every write
-- so corrections stay honest.
CREATE TABLE IF NOT EXISTS calibration_rounds (
    wearer_id   text NOT NULL,
    ordinal     integer NOT NULL,
    session_id  text NOT NULL REFERENCES capture_sessions(id),
    tenant_id   text NOT NULL REFERENCES tenants(id),
    hypotheses  jsonb NOT NULL,
    expected    jsonb NOT NULL,
    recorded_at text NOT NULL,
    PRIMARY KEY (wearer_id, ordinal)
);
CREATE INDEX IF NOT EXISTS calibration_rounds_tenant_idx ON calibration_rounds (tenant_id);
CREATE INDEX IF NOT EXISTS calibration_rounds_wearer_idx ON calibration_rounds (wearer_id);

-- Hash-chained audit trail (ADR-003): seq + digest links.
CREATE TABLE IF NOT EXISTS audit_events (
    seq          bigint PRIMARY KEY,
    at           text NOT NULL,
    actor        text NOT NULL,
    action       text NOT NULL,
    entity_type  text NOT NULL,
    entity_id    text NOT NULL,
    tenant_id    text NOT NULL,
    payload      jsonb NOT NULL DEFAULT '{}',
    prev_digest  text NOT NULL,
    digest       text NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_events_tenant_idx ON audit_events (tenant_id);

-- Public pilot/contact intake (ADR-017): the only unauthenticated
-- write surface. Tenant-less — rows are intake channel state, not
-- engine domain. PII lives here only; the audit chain records just
-- the event (id + interest), never the fields.
CREATE TABLE IF NOT EXISTS partner_inquiries (
    id            text PRIMARY KEY,
    name          text NOT NULL,
    organization  text NOT NULL DEFAULT '',
    email         text NOT NULL,
    interest      text NOT NULL,
    message       text NOT NULL,
    created_at    text NOT NULL
);

-- Caller-token revocations (ADR-018): digests only, never tokens.
-- Platform-scoped service table — verify path refuses any token whose
-- SHA-256 appears here; the chain records caller.revoked events.
CREATE TABLE IF NOT EXISTS revoked_caller_tokens (
    token_sha256 text PRIMARY KEY,
    actor        text NOT NULL,
    revoked_at   text NOT NULL,
    revoked_by   text NOT NULL,
    reason       text NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS revoked_caller_tokens_actor_idx
    ON revoked_caller_tokens (actor);
