-- Migration 024: R5 Agent Custom SKILL.md Files & Version History + Sprint 5 Plain Role Cleanup

CREATE TABLE IF NOT EXISTS skill_files (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    bot_id text NOT NULL,
    name text NOT NULL,
    description text NOT NULL,
    category text NOT NULL DEFAULT 'khusus',
    scan text NOT NULL DEFAULT 'safe',
    scan_findings jsonb NOT NULL DEFAULT '[]',
    enabled boolean NOT NULL DEFAULT true,
    source text NOT NULL DEFAULT 'user',
    bytes int NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (bot_id, name)
);
CREATE INDEX IF NOT EXISTS idx_skill_files_bot ON skill_files (user_id, bot_id);

CREATE TABLE IF NOT EXISTS skill_versions (
    id text PRIMARY KEY,
    user_id text NOT NULL,
    bot_id text NOT NULL,
    skill_name text NOT NULL,
    category text NOT NULL DEFAULT 'khusus',
    content text NOT NULL,
    scan text NOT NULL DEFAULT 'safe',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_skill_versions_lookup ON skill_versions (bot_id, skill_name, created_at DESC);

-- Sprint 5 cleanup: replace overly technical builtin role strings so frontend layperson labels match cleanly
UPDATE bots SET role = 'Project Manager'
  WHERE id = 'bimo' AND role ILIKE '%Flow Controller%';
UPDATE bots SET role = 'Copywriting Specialist'
  WHERE id = 'bram' AND role ILIKE '%Visual Prompt Artist%';
UPDATE bots SET role = 'Visual Designer'
  WHERE id = 'vina' AND role ILIKE '%Mockup Architect%';
UPDATE bots SET role = 'Strategist'
  WHERE id = 'meda' AND role ILIKE '%Marketing Strategist%';
UPDATE bots SET role = 'Researcher'
  WHERE id = 'raka' AND role ILIKE '%Content Research Specialist%';
