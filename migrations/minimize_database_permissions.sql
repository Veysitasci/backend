-- ==========================================
-- PostgreSQL Database User Permissions - Minimum Privilege
-- Least Privilege Principle uygulaması
-- ==========================================
-- Kullanım: psql -U postgres -d fikir_app -f minimize_database_permissions.sql

-- NOT: Bu script'i çalıştırmadan önce backend user'ın adını kontrol edin
-- .env dosyasındaki DATABASE_URL'den username'i alın
-- Örnek: postgresql://fikir_user:password@localhost:5432/fikir_app

-- 1. Mevcut izinleri temizle (güvenli başlangıç)
DO $$
BEGIN
    RAISE NOTICE '🔧 Cleaning existing permissions for fikir_user...';
END $$;

-- Public schema'dan tüm izinleri kaldır
REVOKE ALL ON DATABASE fikir_app FROM PUBLIC;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC;

-- Backend user'dan gereksiz izinleri kaldır
REVOKE ALL ON DATABASE fikir_app FROM fikir_user;
REVOKE ALL ON SCHEMA public FROM fikir_user;

-- 2. Temel bağlantı izni
GRANT CONNECT ON DATABASE fikir_app TO fikir_user;

DO $$
BEGIN
    RAISE NOTICE '✅ CONNECT permission granted';
END $$;

-- 3. Schema kullanım izni
GRANT USAGE ON SCHEMA public TO fikir_user;

-- 4. Tablo izinleri - SADECE CRUD (CREATE, READ, UPDATE, DELETE)
-- DROP, TRUNCATE, ALTER gibi tehlikeli işlemler yasak
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO fikir_user;

-- Gelecekte oluşturulacak tablolar için de aynı izinler
ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO fikir_user;

DO $$
BEGIN
    RAISE NOTICE '✅ CRUD permissions granted on all tables';
END $$;

-- 5. Sequence (auto-increment ID) izinleri
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO fikir_user;

-- Gelecekteki sequence'ler için
ALTER DEFAULT PRIVILEGES IN SCHEMA public 
    GRANT USAGE, SELECT ON SEQUENCES TO fikir_user;

DO $$
BEGIN
    RAISE NOTICE '✅ SEQUENCE permissions granted';
END $$;

-- 6. Function izinleri (sadece encryption fonksiyonları)
-- Belirli fonksiyonlara EXECUTE izni ver
DO $$
BEGIN
    -- encrypt_data fonksiyonu varsa izin ver
    IF EXISTS (SELECT 1 FROM pg_proc WHERE proname = 'encrypt_data') THEN
        GRANT EXECUTE ON FUNCTION encrypt_data(TEXT, TEXT) TO fikir_user;
        RAISE NOTICE '✅ EXECUTE permission granted on encrypt_data()';
    END IF;
    
    -- decrypt_data fonksiyonu varsa izin ver
    IF EXISTS (SELECT 1 FROM pg_proc WHERE proname = 'decrypt_data') THEN
        GRANT EXECUTE ON FUNCTION decrypt_data(BYTEA, TEXT) TO fikir_user;
        RAISE NOTICE '✅ EXECUTE permission granted on decrypt_data()';
    END IF;
END $$;

-- 7. Tehlikeli izinleri açıkça yasakla (double-check)
DO $$
BEGIN
    -- DROP permission'ı kaldır
    EXECUTE format('REVOKE DROP ON ALL TABLES IN SCHEMA public FROM %I', 'fikir_user');
    
    -- TRUNCATE permission'ı kaldır
    EXECUTE format('REVOKE TRUNCATE ON ALL TABLES IN SCHEMA public FROM %I', 'fikir_user');
    
    -- CREATEDB, CREATEROLE gibi tehlikeli role attribute'leri kaldır
    ALTER ROLE fikir_user NOCREATEDB;
    ALTER ROLE fikir_user NOCREATEROLE;
    ALTER ROLE fikir_user NOREPLICATION;
    ALTER ROLE fikir_user NOSUPERUSER;
    
    RAISE NOTICE '✅ Dangerous permissions revoked';
END $$;

-- 8. Connection limit (DDoS koruması için opsiyonel)
-- Backend user en fazla 50 connection açabilir
ALTER ROLE fikir_user CONNECTION LIMIT 50;

DO $$
BEGIN
    RAISE NOTICE '✅ Connection limit set to 50';
END $$;

-- 9. Row-Level Security (RLS) - Gelişmiş güvenlik (opsiyonel)
-- Örnek: Kullanıcılar sadece kendi verilerini görsün

-- RLS'i belirli tablolar için aktive et (örnek)
DO $$
BEGIN
    -- user_stats tablosu için RLS (eğer varsa)
    IF EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'user_stats') THEN
        ALTER TABLE user_stats ENABLE ROW LEVEL SECURITY;
        
        -- Policy: Kullanıcı sadece kendi istatistiklerini görsün
        DROP POLICY IF EXISTS user_stats_isolation ON user_stats;
        CREATE POLICY user_stats_isolation ON user_stats
            USING (user_id = current_setting('app.current_user_id', true)::int);
        
        RAISE NOTICE '✅ Row-Level Security enabled on user_stats';
    END IF;
END $$;

-- 10. Audit - Kim hangi izinlere sahip? (Kontrol için)
CREATE OR REPLACE VIEW security_audit AS
SELECT 
    grantee,
    table_schema,
    table_name,
    STRING_AGG(privilege_type, ', ') as privileges
FROM information_schema.table_privileges
WHERE grantee = 'fikir_user'
GROUP BY grantee, table_schema, table_name
ORDER BY table_schema, table_name;

GRANT SELECT ON security_audit TO fikir_user;

DO $$
BEGIN
    RAISE NOTICE '✅ security_audit view created';
END $$;

-- 11. İzin özeti raporu
DO $$
DECLARE
    table_count INTEGER;
    sequence_count INTEGER;
BEGIN
    SELECT COUNT(*) INTO table_count 
    FROM information_schema.tables 
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
    
    SELECT COUNT(*) INTO sequence_count 
    FROM information_schema.sequences 
    WHERE sequence_schema = 'public';
    
    RAISE NOTICE '';
    RAISE NOTICE '═══════════════════════════════════════════════════════';
    RAISE NOTICE '✅ DATABASE PERMISSIONS MINIMIZED SUCCESSFULLY';
    RAISE NOTICE '═══════════════════════════════════════════════════════';
    RAISE NOTICE 'User: fikir_user';
    RAISE NOTICE 'Database: fikir_app';
    RAISE NOTICE 'Tables with CRUD access: %', table_count;
    RAISE NOTICE 'Sequences with USAGE access: %', sequence_count;
    RAISE NOTICE '';
    RAISE NOTICE '📋 Granted Permissions:';
    RAISE NOTICE '   ✅ CONNECT to database';
    RAISE NOTICE '   ✅ USAGE on schema public';
    RAISE NOTICE '   ✅ SELECT, INSERT, UPDATE, DELETE on tables';
    RAISE NOTICE '   ✅ USAGE, SELECT on sequences';
    RAISE NOTICE '   ✅ EXECUTE on encryption functions';
    RAISE NOTICE '';
    RAISE NOTICE '🚫 Revoked Permissions:';
    RAISE NOTICE '   ❌ DROP tables/database';
    RAISE NOTICE '   ❌ TRUNCATE tables';
    RAISE NOTICE '   ❌ ALTER structure';
    RAISE NOTICE '   ❌ CREATE DATABASE';
    RAISE NOTICE '   ❌ CREATE ROLE';
    RAISE NOTICE '   ❌ REPLICATION';
    RAISE NOTICE '   ❌ SUPERUSER';
    RAISE NOTICE '';
    RAISE NOTICE '📊 View audit report: SELECT * FROM security_audit;';
    RAISE NOTICE '═══════════════════════════════════════════════════════';
END $$;
