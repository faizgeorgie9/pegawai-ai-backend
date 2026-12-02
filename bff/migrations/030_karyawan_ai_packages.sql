-- Migration 030: Karyawan-AI employee packages (shared business profile + package employees)

CREATE TABLE IF NOT EXISTS business_profiles (
    user_id text PRIMARY KEY,
    values jsonb NOT NULL DEFAULT '{}'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT now()
);

-- A package employee remembers which role package it came from, the values chosen at hiring,
-- and what was mapped vs. only recorded (channels, schedules, knowledge, tool availability).
ALTER TABLE bots ADD COLUMN IF NOT EXISTS template_code text;
ALTER TABLE bots ADD COLUMN IF NOT EXISTS package_values jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE bots ADD COLUMN IF NOT EXISTS package_meta jsonb NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS idx_bots_template_code ON bots (user_id, template_code) WHERE template_code IS NOT NULL;
