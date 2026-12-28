-- 0002: partner inquiry intake (ADR-017)
CREATE TABLE IF NOT EXISTS partner_inquiries (
    id            text PRIMARY KEY,
    name          text NOT NULL,
    organization  text NOT NULL DEFAULT '',
    email         text NOT NULL,
    interest      text NOT NULL,
    message       text NOT NULL,
    created_at    text NOT NULL
);
