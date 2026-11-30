-- Migration 025: R1 Non-Text Run Artifacts (images, video, audio, documents)

CREATE TABLE IF NOT EXISTS artifacts (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    bot_id text NOT NULL,
    run_id text,
    session_id text,
    name text NOT NULL,
    mime text NOT NULL,
    bytes bigint NOT NULL,
    sha256 text NOT NULL,
    width int,
    height int,
    duration_ms int,
    storage_path text NOT NULL,
    public_token text UNIQUE,
    public_expires_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_artifacts_user_created ON artifacts (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_artifacts_user_bot ON artifacts (user_id, bot_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_artifacts_run ON artifacts (run_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_public_token ON artifacts (public_token) WHERE public_token IS NOT NULL;
