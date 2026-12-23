-- Migration 035: one business = one workspace ("kantor").
--
-- Before this, every account was its own tenant: `bots.user_id`, `kb_items.user_id`, `schedules`, `tasks`,
-- `groups`, `chat_sessions`, `business_profiles(user_id PK)` and the plan were all per login account, and
-- `users.company` was a display string nobody joined on.
--
-- After it: a `workspaces` row names one business, its owner (the account allowed to manage it) and its
-- `tenant_user_id` — the account whose existing data IS the workspace's data. Every tenant table keeps its
-- `user_id` key; it now holds the workspace's tenant id instead of the poster's id, so sharing an owner's AI
-- employees and data with members needs no schema change on the 26 tenant tables and no query rewrite.
-- Members are `users.workspace_id`; the role stays the free-text `users.role`, where owner/admin/super_admin
-- are the workspace admins (see bff/workspace.py).
--
-- Idempotent: every step is a no-op when it already ran. Safe on the live database.

create table if not exists workspaces (
    id text primary key,
    name text not null,
    owner_user_id text not null references users(id),
    tenant_user_id text not null references users(id),
    plan_id text not null references plans(id),
    created_at timestamptz not null default now()
);
create unique index if not exists idx_workspaces_tenant on workspaces (tenant_user_id);

alter table users add column if not exists workspace_id text references workspaces(id);
-- A member created from Pengaturan > Anggota tim logs in with a temporary password and must replace it first.
alter table users add column if not exists must_change_password boolean not null default false;

-- Chat privacy: who started a conversation. NULL means the workspace owner (every pre-existing row).
alter table chat_sessions add column if not exists created_by text;

-- Groups can hold human members too, and a human message keeps its sender's name.
alter table group_messages add column if not exists sender_id text;
alter table group_messages add column if not exists sender_name text;
create table if not exists group_human_members (
    group_id uuid not null references groups(id) on delete cascade,
    user_id text not null references users(id),
    primary key (group_id, user_id)
);
create index if not exists idx_group_human_members_user on group_human_members (user_id);

-- There is no free plan: `gratis` becomes `starter` (same numbers, new label).
-- Every column moves with the label, including the subscription limits 032_subscription_limits added
-- (seats, model tiers, storage quota): a plan's id is referenced by users and workspaces, so the row is
-- copied and the old one removed instead of renaming the primary key.
insert into plans (id, name, max_bots, max_groups, max_concurrent_runs, group_send_token_budget, sort, monthly_usd,
                   max_seats, allowed_model_tiers, storage_quota_bytes)
select 'starter', 'Starter', max_bots, max_groups, max_concurrent_runs, group_send_token_budget, sort, monthly_usd,
       max_seats, allowed_model_tiers, storage_quota_bytes
from plans where id = 'gratis'
on conflict (id) do nothing;

update users set plan_id = 'starter' where plan_id = 'gratis';
update workspaces set plan_id = 'starter' where plan_id = 'gratis';

delete from plans where id = 'gratis';

-- One workspace per existing account, except the Colorbox merge below: there, the accounts that already work
-- for one business (owner + two staff) become members of it, and their data moves to the workspace's tenant.
do $$
declare
    tbl text;
    colorbox text[] := array['default', 'user_owner', 'user_cs', 'user_marketing'];
    moved text[] := array['user_owner', 'user_cs', 'user_marketing'];
    tenant_tables text[] := array[
        'ai_credentials', 'artifacts', 'bot_channels', 'bots', 'business_profiles', 'chat_sessions',
        'connections', 'evaluations', 'groups', 'kb_chunks', 'kb_items', 'oauth_states', 'pending_actions',
        'runs', 'schedule_occurrences', 'schedules', 'sequences', 'settings', 'skill_files', 'skill_versions',
        'social_posts', 'tasks', 'telegram_chats', 'telegram_pairings', 'whatsapp_handovers', 'whatsapp_messages'
    ];
begin
    -- The merge depends on the ids this installation really has: a missing account is skipped, never invented.
    if exists (select 1 from users where id = 'default') then
        insert into workspaces (id, name, owner_user_id, tenant_user_id, plan_id)
        values ('ws_colorbox', coalesce((select nullif(btrim(company), '') from users where id = 'default'), 'Colorbox'),
                case when exists (select 1 from users where id = 'user_owner') then 'user_owner' else 'default' end,
                'default',
                coalesce((select id from plans where id = 'bisnis'), (select plan_id from users where id = 'default')))
        on conflict (id) do nothing;

        -- Both accounts already kept their (login) passwords; only new members are forced to change one.
        update users set workspace_id = 'ws_colorbox', must_change_password = false
        where id = any(colorbox) and (workspace_id is null or workspace_id = 'ws_colorbox');

        foreach tbl in array tenant_tables loop
            if to_regclass(tbl) is not null
               and exists (select 1 from information_schema.columns
                           where table_schema = current_schema() and table_name = tbl and column_name = 'user_id') then
                execute format('update %I set user_id = %L where user_id = any(%L) and user_id <> %L',
                               tbl, 'default', moved, 'default');
            end if;
        end loop;
    end if;
end $$;

-- Everyone else gets a workspace of their own, owned by themselves, with their current plan.
insert into workspaces (id, name, owner_user_id, tenant_user_id, plan_id)
select 'ws_' || u.id,
       coalesce(nullif(btrim(coalesce(u.company, '')), ''), nullif(btrim(u.name), ''), 'Ruang kerja'),
       u.id,
       u.id,
       u.plan_id
from users u
where u.workspace_id is null
on conflict (id) do nothing;

update users u
set workspace_id = 'ws_' || u.id
where u.workspace_id is null
  and exists (select 1 from workspaces w where w.id = 'ws_' || u.id);
