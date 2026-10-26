ALTER TABLE feedbacks ADD COLUMN IF NOT EXISTS source VARCHAR(50);
CREATE INDEX IF NOT EXISTS ix_feedbacks_source ON feedbacks (source);
ALTER TABLE bug_reports ADD COLUMN IF NOT EXISTS source VARCHAR(50);
CREATE INDEX IF NOT EXISTS ix_bug_reports_source ON bug_reports (source);
