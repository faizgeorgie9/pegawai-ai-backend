-- Migration 039: External Group Sync (Web Group <-> External Telegram Group / Forum Topic)
--
-- Links a Pegawai AI multi-bot Web Group to an external Telegram group (or Forum Topic via thread_id).
-- Telegram Bot API never delivers messages from Bot A to Bot B, so BFF groups.py orchestrates turns
-- server-side and fans out replies to the linked Telegram chat.

CREATE TABLE IF NOT EXISTS external_group_links (
    id text PRIMARY KEY,
    group_id uuid NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    user_id text NOT NULL,
    channel text NOT NULL DEFAULT 'telegram' CHECK (channel IN ('telegram')),
    external_chat_id bigint NOT NULL,
    thread_id bigint,
    title text,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_external_group_links_chat_topic
    ON external_group_links (channel, external_chat_id, COALESCE(thread_id, 0));

CREATE INDEX IF NOT EXISTS idx_external_group_links_group
    ON external_group_links (group_id);

CREATE TABLE IF NOT EXISTS external_group_pairings (
    code text PRIMARY KEY,
    group_id uuid NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
    user_id text NOT NULL,
    channel text NOT NULL DEFAULT 'telegram' CHECK (channel IN ('telegram')),
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_external_group_pairings_group
    ON external_group_pairings (group_id, expires_at DESC);
