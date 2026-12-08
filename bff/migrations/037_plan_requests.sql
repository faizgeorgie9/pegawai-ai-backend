-- Migration 034: package requests ("Permintaan paket") and the archive columns a downgrade needs.
--
-- An owner no longer switches packages directly: they ask for one, and the platform team (config
-- PLATFORM_ADMIN_EMAILS, by definition the people at Pegawai AI) approves or rejects it. One request may
-- be pending per workspace (the partial unique index is the rule, not a check in application code).
--
-- A downgrade must first release capacity. The owner picks which AI employees, groups and members to let
-- go; the picks are stored on the request (`release`) and applied only when it is approved:
--   * bots.archived_at / groups.archived_at: the row, its memory, history and settings stay; an archived
--     row is not counted against the plan and is not working until it is activated again.
--   * members: the existing users.is_active = false + token_version bump (deactivation), never the owner.
--
-- Idempotent: every step is a no-op when it already ran. Safe on the live database.

alter table bots add column if not exists archived_at timestamptz;
alter table groups add column if not exists archived_at timestamptz;

create index if not exists idx_bots_active_tenant on bots (user_id) where deleted_at is null and archived_at is null;
create index if not exists idx_groups_active_tenant on groups (user_id) where deleted_at is null and archived_at is null;

create table if not exists plan_requests (
    id text primary key,
    workspace_id text not null references workspaces(id),
    created_by text not null references users(id),
    from_plan_id text not null references plans(id),
    to_plan_id text not null references plans(id),
    status text not null default 'pending'
        check (status in ('pending', 'approved', 'rejected', 'cancelled')),
    -- {"bots": [id], "groups": [id], "members": [id]} chosen by the owner on the release screen.
    release jsonb not null default '{}'::jsonb,
    note text,                         -- the platform team's answer on a rejection
    decided_by text references users(id),
    decided_at timestamptz,
    created_at timestamptz not null default now()
);

-- One pending request per workspace: the second can only be made after the first is decided or cancelled.
create unique index if not exists idx_plan_requests_one_pending
    on plan_requests (workspace_id) where status = 'pending';
create index if not exists idx_plan_requests_workspace on plan_requests (workspace_id, created_at desc);
