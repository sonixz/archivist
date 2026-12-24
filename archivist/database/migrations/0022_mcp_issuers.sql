-- 0022_mcp_issuers: issuers (Loop 014). An issuer is a token the owner hands to a program that starts agents: it can
-- only make an access (a row of mcp_clients) within the level and the trust fixed here, and revoke the accesses it
-- made. Two tables of Archivist's own: mcp_clients, a table of the source, is not altered.

CREATE TABLE IF NOT EXISTS mcp_issuers (
    id           TEXT PRIMARY KEY,
    name         TEXT NOT NULL,
    level        TEXT NOT NULL,               -- the widest level of an access it may make
    direct       INTEGER NOT NULL DEFAULT 0,  -- the trust every access it makes takes
    max_live     INTEGER NOT NULL,            -- how many of its accesses may be live at once
    token_hash   TEXT NOT NULL UNIQUE,        -- never the token
    created_at   TEXT NOT NULL,
    last_used    TEXT,
    made         INTEGER NOT NULL DEFAULT 0,  -- accesses made, ever
    refused      INTEGER NOT NULL DEFAULT 0,  -- requests refused: a wider level, the limit, an access of another's
    last_refusal TEXT,                        -- the sentence of the last one
    revoked_at   TEXT
);

CREATE TABLE IF NOT EXISTS mcp_issued (
    client_id TEXT PRIMARY KEY,               -- mcp_clients.id
    issuer_id TEXT NOT NULL,
    made_at   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mcp_issued_issuer ON mcp_issued (issuer_id);
