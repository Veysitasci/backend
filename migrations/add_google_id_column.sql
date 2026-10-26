-- Migration: Add google_id column to user table for Google OAuth
-- Created: 2026-04-12

-- Add google_id column
ALTER TABLE "user" ADD COLUMN IF NOT EXISTS google_id VARCHAR(100) UNIQUE;

-- Create index for faster lookups
CREATE INDEX IF NOT EXISTS idx_user_google_id ON "user"(google_id);

-- Verify
SELECT column_name, data_type, is_nullable 
FROM information_schema.columns 
WHERE table_name = 'user' AND column_name = 'google_id';
