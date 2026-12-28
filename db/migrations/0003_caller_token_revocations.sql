-- 0003: caller-token revocation list (ADR-018).
-- Stores SHA-256 digests of revoked caller tokens — never the tokens
-- themselves: a leaked dump can't replay anything, and the digest is
-- all the verify path needs to refuse. Service-layer table (not a
-- src/schemas record), platform-scoped like partner_inquiries.
CREATE TABLE IF NOT EXISTS revoked_caller_tokens (
    token_sha256 text PRIMARY KEY,
    actor        text NOT NULL,
    revoked_at   text NOT NULL,
    revoked_by   text NOT NULL,
    reason       text NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS revoked_caller_tokens_actor_idx
    ON revoked_caller_tokens (actor);
