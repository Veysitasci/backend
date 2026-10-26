-- Migration: Add missing columns to user_stats table
-- Run this SQL script to add the missing columns: allow_emails, is_online_visible, is_private

-- Add allow_emails column (default: true)
ALTER TABLE user_stats 
ADD COLUMN IF NOT EXISTS allow_emails BOOLEAN DEFAULT TRUE;

-- Add is_online_visible column (default: true)
ALTER TABLE user_stats 
ADD COLUMN IF NOT EXISTS is_online_visible BOOLEAN DEFAULT TRUE;

-- Add is_private column (default: false)
ALTER TABLE user_stats 
ADD COLUMN IF NOT EXISTS is_private BOOLEAN DEFAULT FALSE;

-- Update existing rows to have default values
UPDATE user_stats 
SET allow_emails = TRUE 
WHERE allow_emails IS NULL;

UPDATE user_stats 
SET is_online_visible = TRUE 
WHERE is_online_visible IS NULL;

UPDATE user_stats 
SET is_private = FALSE 
WHERE is_private IS NULL;

