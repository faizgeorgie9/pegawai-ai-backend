-- Sprint 7: Subscription Package limits (seat quotas, model tier access control, storage quota)

ALTER TABLE plans ADD COLUMN IF NOT EXISTS max_seats int NOT NULL DEFAULT 2;
ALTER TABLE plans ADD COLUMN IF NOT EXISTS allowed_model_tiers text[] NOT NULL DEFAULT ARRAY['fast'];
ALTER TABLE plans ADD COLUMN IF NOT EXISTS storage_quota_bytes bigint NOT NULL DEFAULT 536870912;

UPDATE plans SET
    max_seats = 2,
    allowed_model_tiers = ARRAY['fast'],
    storage_quota_bytes = 536870912
WHERE id = 'gratis';

UPDATE plans SET
    max_seats = 10,
    allowed_model_tiers = ARRAY['fast', 'balanced'],
    storage_quota_bytes = 5368709120
WHERE id = 'pro';

UPDATE plans SET
    max_seats = 50,
    allowed_model_tiers = ARRAY['fast', 'balanced', 'advanced', 'multimodal'],
    storage_quota_bytes = 26843545600
WHERE id = 'bisnis';
