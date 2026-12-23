-- Migration 020: Authentication & User Credentials for Multi-Tenant Support

ALTER TABLE users 
    ADD COLUMN IF NOT EXISTS email text,
    ADD COLUMN IF NOT EXISTS password_hash text,
    ADD COLUMN IF NOT EXISTS salt text,
    ADD COLUMN IF NOT EXISTS role text NOT NULL DEFAULT 'member',
    ADD COLUMN IF NOT EXISTS company text DEFAULT 'Colorbox',
    ADD COLUMN IF NOT EXISTS is_active boolean NOT NULL DEFAULT true;

-- Ensure email is unique when present
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_unique ON users(email) WHERE email IS NOT NULL;

-- The one account a new installation starts with. It has no password here, so nobody can sign in until the
-- operator sets ADMIN_PASSWORD (auth.ensure_admin_password). Never seed a password: this file is public.
UPDATE users 
SET email = 'admin@pegawai.ai',
    role = 'admin',
    company = 'Pegawai AI',
    name = 'Super Admin'
WHERE id = 'default';
