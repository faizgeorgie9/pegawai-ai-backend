-- Migration 031: drop recurring schedules left behind by already-deleted package employees.
-- `delete_bot` now cancels a bot's schedules itself; this clears the rows created before that fix,
-- so the scheduler stops producing tasks (and failed Papan Tugas cards) for removed profiles.

WITH gone AS (
    SELECT s.id
    FROM schedules s
    JOIN bots b ON b.id = s.bot_id AND b.user_id = s.user_id
    WHERE b.deleted_at IS NOT NULL
      AND s.kind = 'recurring'
      AND s.status <> 'cancelled'
), archived AS (
    UPDATE tasks t
    SET status = 'archived', outcome = 'cancelled', completed_at = now(),
        scheduled_at = NULL, updated_at = now()
    FROM gone
    WHERE t.schedule_id = gone.id
      AND t.status IN ('scheduled', 'todo', 'ready')
)
DELETE FROM schedules s USING gone
WHERE s.id = gone.id;
