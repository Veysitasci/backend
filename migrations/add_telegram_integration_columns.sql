-- Add Telegram Integration columns to user table
-- Migration: add_telegram_integration_columns.sql
-- Date: 2026-06-18

ALTER TABLE "user" 
ADD COLUMN IF NOT EXISTS telegram_id VARCHAR(50) UNIQUE,
ADD COLUMN IF NOT EXISTS telegram_otp VARCHAR(128),
ADD COLUMN IF NOT EXISTS telegram_otp_expires_at TIMESTAMP;

CREATE INDEX IF NOT EXISTS idx_user_telegram_id ON "user"(telegram_id);

COMMENT ON COLUMN "user".telegram_id IS 'Telegram user ID for bot integration';
COMMENT ON COLUMN "user".telegram_otp IS 'One-time password for Telegram bot linking';
COMMENT ON COLUMN "user".telegram_otp_expires_at IS 'Expiration time for Telegram OTP';
