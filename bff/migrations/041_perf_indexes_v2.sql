-- Migration 041: Additional composite & functional indexes for high-traffic BFF queries.

-- Handover & WhatsApp message lookups per tenant + sender (handover.py, whatsapp.py)
CREATE INDEX IF NOT EXISTS idx_whatsapp_messages_user_sender_created
    ON whatsapp_messages (user_id, sender, created_at DESC);

-- Per-session usage, thinking times, and activity queries (usage.py, main.py)
CREATE INDEX IF NOT EXISTS idx_runs_user_session_created
    ON runs (user_id, session_id, created_at DESC);

-- Tool activity feed and lateral started/completed lookup (main.py /api/activity)
CREATE INDEX IF NOT EXISTS idx_run_events_run_type_id
    ON run_events (run_id, type, id DESC);

CREATE INDEX IF NOT EXISTS idx_run_events_type_id
    ON run_events (type, id DESC);

-- Case-insensitive email lookup on login, register, and invite creation (auth.py, workspace.py)
CREATE INDEX IF NOT EXISTS idx_users_lower_email
    ON users (LOWER(email));

-- Scheduled task lookups & board sorting (tasks.py, scheduler.py)
CREATE INDEX IF NOT EXISTS idx_tasks_schedule_status
    ON tasks (schedule_id, status)
    WHERE schedule_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_tasks_user_updated
    ON tasks (user_id, updated_at DESC);

-- Knowledge base tenant filtering & URL deduplication (kb.py)
CREATE INDEX IF NOT EXISTS idx_kb_chunks_user
    ON kb_chunks (user_id);

CREATE INDEX IF NOT EXISTS idx_kb_items_user_source
    ON kb_items (user_id, source)
    WHERE source IS NOT NULL;
