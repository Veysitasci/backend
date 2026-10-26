-- ==========================================
-- PostgreSQL Field-Level Encryption Setup
-- pgcrypto extension ile hassas veriler için encryption
-- ==========================================
-- Kullanım: psql -U postgres -d fikir_app -f enable_pgcrypto_encryption.sql

-- 1. pgcrypto extension'ı aktive et
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 2. Encryption key'i saklamak için secure schema oluştur
-- NOT: Production'da key management için AWS KMS, HashiCorp Vault kullanılmalı
CREATE SCHEMA IF NOT EXISTS secure;

-- 3. Hassas veriler için yeni tablolar (opsiyonel - mevcut tablolara da eklenebilir)
-- Örnek: Kullanıcı telefon numaraları ve adresler için

-- Mevcut user tablosuna encrypted column'lar ekle (eğer yoksa)
DO $$
BEGIN
    -- Phone number encryption column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='user' AND column_name='phone_encrypted') THEN
        ALTER TABLE "user" ADD COLUMN phone_encrypted BYTEA;
        COMMENT ON COLUMN "user".phone_encrypted IS 'pgcrypto ile encrypt edilmiş telefon numarası';
    END IF;
    
    -- Address encryption column
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='user' AND column_name='address_encrypted') THEN
        ALTER TABLE "user" ADD COLUMN address_encrypted BYTEA;
        COMMENT ON COLUMN "user".address_encrypted IS 'pgcrypto ile encrypt edilmiş adres bilgisi';
    END IF;
    
    -- National ID encryption column (kimlik no için)
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                   WHERE table_name='user' AND column_name='national_id_encrypted') THEN
        ALTER TABLE "user" ADD COLUMN national_id_encrypted BYTEA;
        COMMENT ON COLUMN "user".national_id_encrypted IS 'pgcrypto ile encrypt edilmiş kimlik numarası';
    END IF;
END $$;

-- 4. Encryption/Decryption helper functions
-- Backend'den kullanmak için PostgreSQL fonksiyonları

-- Encrypt fonksiyonu (symmetric encryption - AES256)
CREATE OR REPLACE FUNCTION encrypt_data(data TEXT, encryption_key TEXT)
RETURNS BYTEA AS $$
BEGIN
    -- pgp_sym_encrypt kullanarak AES-256 encryption
    RETURN pgp_sym_encrypt(data, encryption_key, 'cipher-algo=aes256');
END;
$$ LANGUAGE plpgsql;

-- Decrypt fonksiyonu
CREATE OR REPLACE FUNCTION decrypt_data(encrypted_data BYTEA, encryption_key TEXT)
RETURNS TEXT AS $$
BEGIN
    -- Null check
    IF encrypted_data IS NULL THEN
        RETURN NULL;
    END IF;
    -- pgp_sym_decrypt kullanarak decryption
    RETURN pgp_sym_decrypt(encrypted_data, encryption_key);
EXCEPTION
    WHEN OTHERS THEN
        -- Decryption hatası durumunda NULL döndür
        RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- 5. Örnek kullanım (Test için)
-- UYARI: Gerçek encryption key'i .env dosyasında saklayın!
-- Backend'den kullanım örneği:

-- Encrypt example:
-- INSERT INTO "user" (username, email, password_hash, phone_encrypted) 
-- VALUES ('testuser', 'test@example.com', 'hash123', 
--         encrypt_data('05551234567', 'your-secret-encryption-key'));

-- Decrypt example:
-- SELECT username, decrypt_data(phone_encrypted, 'your-secret-encryption-key') as phone 
-- FROM "user" WHERE id = 1;

-- 6. Mevcut plaintext verileri encrypt etmek için migration script (isteğe bağlı)
-- NOT: Bu script sadece örnek. Production'da dikkatli kullanın!
/*
DO $$
DECLARE
    encryption_key TEXT := 'your-secret-encryption-key-from-env';
    user_record RECORD;
BEGIN
    -- Örnek: student_no'yu encrypt et (eğer plaintext'te saklanıyorsa)
    FOR user_record IN SELECT id, student_no FROM "user" WHERE student_no IS NOT NULL LOOP
        UPDATE "user" 
        SET national_id_encrypted = encrypt_data(user_record.student_no, encryption_key)
        WHERE id = user_record.id;
    END LOOP;
    
    RAISE NOTICE 'Encryption migration completed for % users', (SELECT COUNT(*) FROM "user" WHERE student_no IS NOT NULL);
END $$;
*/

-- 7. Index oluşturma (encrypted column'lar için index genel olarak kullanışsız ama hash index kullanılabilir)
-- Şifreli veriler üzerinde arama yapmak için önce decrypt etmek gerekir

-- 8. Audit log (Kim hangi veriyi decrypt etti?)
CREATE TABLE IF NOT EXISTS data_access_log (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES "user"(id),
    accessed_user_id INTEGER REFERENCES "user"(id),
    data_type VARCHAR(50),  -- 'phone', 'address', 'national_id' etc.
    accessed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    ip_address VARCHAR(45),
    purpose TEXT
);

CREATE INDEX idx_data_access_log_user ON data_access_log(user_id);
CREATE INDEX idx_data_access_log_accessed_user ON data_access_log(accessed_user_id);
CREATE INDEX idx_data_access_log_timestamp ON data_access_log(accessed_at);

COMMENT ON TABLE data_access_log IS 'Hassas verilere erişim log''u (GDPR compliance için)';

-- 9. Permissions - encryption fonksiyonlarını sadece backend user kullanabilsin
GRANT EXECUTE ON FUNCTION encrypt_data(TEXT, TEXT) TO fikir_user;
GRANT EXECUTE ON FUNCTION decrypt_data(BYTEA, TEXT) TO fikir_user;

-- 10. Script tamamlandı mesajı
DO $$
BEGIN
    RAISE NOTICE '✅ pgcrypto encryption setup completed successfully!';
    RAISE NOTICE '📝 Next steps:';
    RAISE NOTICE '   1. .env dosyasına ENCRYPTION_KEY ekleyin';
    RAISE NOTICE '   2. Backend kodunda encrypt_data() ve decrypt_data() fonksiyonlarını kullanın';
    RAISE NOTICE '   3. Hassas veriler için encrypted column''ları kullanmaya başlayın';
    RAISE NOTICE '   4. Mevcut plaintext verileri migrate edin (opsiyonel)';
END $$;
