-- Migration: Add user_pet table
-- Date: 2026-12-29
-- Description: Pet (yoldas) kaydinin cihazlar arasi esitlenmesi.
-- Uygulama RUN_STARTUP_MIGRATIONS acikken tabloyu kendisi olusturur; serverless kurulumda bir kez elle calistirilir.

CREATE TABLE IF NOT EXISTS user_pet (
    user_id INTEGER PRIMARY KEY REFERENCES "user"(id) ON DELETE CASCADE,
    data TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    recent_writes TEXT NOT NULL DEFAULT '[]',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
