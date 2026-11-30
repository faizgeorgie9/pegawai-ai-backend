-- Migration 026: R4 User-Owned AI Provider Credentials (BYOK + OpenRouter OAuth PKCE)

CREATE TABLE IF NOT EXISTS ai_credentials (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    provider text NOT NULL CHECK (provider IN ('openrouter', 'anthropic', 'openai', 'gemini', 'opencode-zen', 'opencode-go')),
    method text NOT NULL DEFAULT 'api_key' CHECK (method IN ('oauth', 'api_key')),
    label text NOT NULL DEFAULT '',
    secret_enc text NOT NULL,
    last4 text NOT NULL,
    status text NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'invalid')),
    checked_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, provider)
);

CREATE INDEX IF NOT EXISTS idx_ai_credentials_user ON ai_credentials (user_id, created_at DESC);
