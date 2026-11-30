-- Migration 029: Persistent WhatsApp customer handover state (K3 Pelanggan)

CREATE TABLE IF NOT EXISTS whatsapp_handovers (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    sender text NOT NULL,
    customer text NOT NULL DEFAULT '',
    bot_id text NOT NULL DEFAULT 'siti',
    state text NOT NULL DEFAULT 'bot' CHECK (state IN ('bot', 'needs_human', 'human')),
    reason text NOT NULL DEFAULT '' CHECK (reason IN ('', 'asked_human', 'complaint', 'refund', 'bot_unsure', 'other')),
    taken_by text NOT NULL DEFAULT '',
    resume_at timestamptz,
    since timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, sender)
);

CREATE INDEX IF NOT EXISTS idx_wa_handovers_user_state ON whatsapp_handovers (user_id, state, updated_at DESC);
