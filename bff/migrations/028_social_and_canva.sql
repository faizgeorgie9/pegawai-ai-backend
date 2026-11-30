-- Migration 028: R2 Instagram (per-user Business/Creator) and Canva (per-user OAuth + MCP)

ALTER TABLE connections DROP CONSTRAINT IF EXISTS connections_provider_check;
ALTER TABLE connections ADD CONSTRAINT connections_provider_check
    CHECK (provider IN ('gdrive', 'gmail', 'notion', 'instagram', 'canva', 'youtube', 'tiktok'));

ALTER TABLE connections ADD COLUMN IF NOT EXISTS meta jsonb NOT NULL DEFAULT '{}'::jsonb;

CREATE TABLE IF NOT EXISTS social_posts (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    bot_id text NOT NULL,
    platform text NOT NULL DEFAULT 'instagram' CHECK (platform IN ('instagram')),
    kind text NOT NULL DEFAULT 'image' CHECK (kind IN ('image', 'carousel', 'reel')),
    caption text NOT NULL DEFAULT '',
    attachment_ids jsonb NOT NULL DEFAULT '[]'::jsonb,
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'awaiting_approval', 'publishing', 'published', 'failed')),
    remote_id text,
    permalink text,
    error text,
    created_at timestamptz NOT NULL DEFAULT now(),
    published_at timestamptz
);

CREATE INDEX IF NOT EXISTS idx_social_posts_user ON social_posts (user_id, platform, created_at DESC);
