-- Migration 033: invite links for a workspace ("Undang anggota").
--
-- The owner/admin creates an invite for one email address and one role. The server keeps only the SHA-256 of
-- the token in the link: reading this table cannot produce a working link. An invite is single use, expires
-- after seven days, and is bound to the invited email (accepting creates that account, never merges an
-- existing one). Pending invites count as seats, so a plan cannot be oversold by sending links.

create table if not exists workspace_invites (
    id text primary key,
    workspace_id text not null references workspaces(id) on delete cascade,
    email text not null,
    role text not null,
    token_hash text not null unique,
    created_by text not null references users(id),
    created_at timestamptz not null default now(),
    expires_at timestamptz not null,
    accepted_at timestamptz,
    accepted_user_id text references users(id),
    cancelled_at timestamptz
);

create index if not exists idx_workspace_invites_workspace
    on workspace_invites (workspace_id, created_at desc);
create index if not exists idx_workspace_invites_live
    on workspace_invites (workspace_id, expires_at)
    where accepted_at is null and cancelled_at is null;
