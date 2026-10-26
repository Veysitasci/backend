-- Migration: Forum istatistikleri ve puanları leaderboard'a eklendi
-- Tarih: 2026-01-03

-- Forum puanları kolonu ekle
ALTER TABLE leaderboard ADD COLUMN IF NOT EXISTS forum_points INTEGER DEFAULT 0;

-- Forum istatistik kolonları ekle
ALTER TABLE leaderboard ADD COLUMN IF NOT EXISTS forum_questions INTEGER DEFAULT 0;
ALTER TABLE leaderboard ADD COLUMN IF NOT EXISTS forum_comments INTEGER DEFAULT 0;

-- Mevcut kayıtlar için varsayılan değerleri güncelle
UPDATE leaderboard SET forum_points = 0 WHERE forum_points IS NULL;
UPDATE leaderboard SET forum_questions = 0 WHERE forum_questions IS NULL;
UPDATE leaderboard SET forum_comments = 0 WHERE forum_comments IS NULL;

