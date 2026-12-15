-- Migration 040: Sprint 8 VPS Performance & Query Indexes (z8xxqwmx2g)
--
-- Idempotent composite/partial indexes targeting the hottest polled endpoints (/api/me,
-- /api/subscription/status, /api/runs, /api/chat sessions) and periodic cleanup loops.

-- Speeds up monthly cost aggregation (`costs.month`), `engine.tokens_month`, and `/api/runs` history.
CREATE INDEX IF NOT EXISTS idx_runs_user_created
    ON runs (user_id, created_at DESC);

-- Speeds up workspace active seat count in `/api/me` and `subscription.workspace_seats`.
CREATE INDEX IF NOT EXISTS idx_users_workspace_active
    ON users (workspace_id)
    WHERE is_active;

-- Speeds up listing recent chat sessions per tenant. chat_sessions has no updated_at (001_init); created_at it is.
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_created
    ON chat_sessions (user_id, created_at DESC);

-- Speeds up periodic cleanup of expired OAuth states and group pairing codes.
CREATE INDEX IF NOT EXISTS idx_oauth_states_expires
    ON oauth_states (expires_at);

CREATE INDEX IF NOT EXISTS idx_external_group_pairings_expires
    ON external_group_pairings (expires_at);
