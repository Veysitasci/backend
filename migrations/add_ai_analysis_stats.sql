-- Migration: Add AI Spiritual Analysis tracking columns to user_stats table
-- Run this SQL script on your PostgreSQL database to fix the "column does not exist" error.

-- Add last_ai_analysis_date column
ALTER TABLE user_stats 
ADD COLUMN IF NOT EXISTS last_ai_analysis_date DATE;

-- Add last_ai_analysis_text column
ALTER TABLE user_stats 
ADD COLUMN IF NOT EXISTS last_ai_analysis_text TEXT;

-- Add daily_ai_analysis_count column (default: 0)
ALTER TABLE user_stats 
ADD COLUMN IF NOT EXISTS daily_ai_analysis_count INTEGER DEFAULT 0;

-- Update existing rows to have default values for count
UPDATE user_stats 
SET daily_ai_analysis_count = 0 
WHERE daily_ai_analysis_count IS NULL;
