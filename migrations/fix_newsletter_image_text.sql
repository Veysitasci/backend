-- Migration: Change newsletter image column from varchar(500) to TEXT
-- Created: 2026-04-07

ALTER TABLE newsletters ALTER COLUMN image TYPE TEXT;
