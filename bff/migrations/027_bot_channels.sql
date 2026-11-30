-- Migration 027: R3 Per-Agent Telegram Bots (Managed Bots + BotFather fallback + allowlist)

CREATE TABLE IF NOT EXISTS bot_channels (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    bot_id text NOT NULL,
    platform text NOT NULL DEFAULT 'telegram' CHECK (platform IN ('telegram')),
    telegram_bot_id bigint,
    owner_tg_id bigint,
    username text,
    token_enc text,
    allowed_user_ids bigint[] NOT NULL DEFAULT '{}',
    allowed_names jsonb NOT NULL DEFAULT '{}',
    pending_users jsonb NOT NULL DEFAULT '[]',
    method text NOT NULL DEFAULT 'managed' CHECK (method IN ('managed', 'manual')),
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'connected', 'error')),
    error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (bot_id, platform)
);

CREATE INDEX IF NOT EXISTS idx_bot_channels_user ON bot_channels (user_id, bot_id);
CREATE INDEX IF NOT EXISTS idx_bot_channels_tg_bot ON bot_channels (telegram_bot_id) WHERE telegram_bot_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS telegram_pairings (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    bot_id text NOT NULL,
    suggested_username text NOT NULL,
    manager_username text NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'completed', 'expired', 'cancelled')),
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_telegram_pairings_bot ON telegram_pairings (bot_id, status, expires_at DESC);
