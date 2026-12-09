-- The account that owns a workspace manages it. 035 kept legacy roles (member, demo), which made two demo
-- owners read-only in their own workspace. Promote every workspace owner whose role is not already an admin role.
UPDATE users u SET role = 'owner'
FROM workspaces w
WHERE w.owner_user_id = u.id
  AND u.role !~* '^(owner|admin|super_?admin)$';
