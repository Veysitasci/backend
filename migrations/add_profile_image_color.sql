-- Migration: Add profile_image_color column to users table
-- Date: 2026-01-01
-- Description: Add profile_image_color column to store cover background color preference

ALTER TABLE users ADD COLUMN profile_image_color VARCHAR(7) DEFAULT '#10B981';
