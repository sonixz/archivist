-- 0021_mcp_calls: the journal of the agents' calls (Loop 009). One row per tools/call: when, who, which tool, how long,
-- the size of the answer and how it ended. Never the arguments, the answer or a token. The first migration of
-- Archivist's own: 0001 to 0020 are the source's.

CREATE TABLE IF NOT EXISTS mcp_calls (
    id          INTEGER PRIMARY KEY AUTOINCREMENT, -- never used twice: pages are read by it
    at          TEXT NOT NULL,                     -- when the call ended, UTC
    client_id   TEXT NOT NULL,
    client_name TEXT NOT NULL,                     -- as it was that day
    tool        TEXT NOT NULL,
    ms          INTEGER NOT NULL,
    size        INTEGER NOT NULL,                  -- bytes of the tool's answer
    outcome     TEXT NOT NULL,                     -- ok, refused, failed
    reason      TEXT                               -- refused or failed: the sentence the client got
);
CREATE INDEX IF NOT EXISTS idx_mcp_calls_at ON mcp_calls (at);
