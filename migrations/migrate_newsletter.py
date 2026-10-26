#!/usr/bin/env python3
"""
SQLite Migration Script - Newsletter image column String(500) -> Text
"""

import sqlite3
import os

DB_PATH = 'instance/islamic_app.db'

if not os.path.exists(DB_PATH):
    print(f"❌ Database not found: {DB_PATH}")
    exit(1)

conn = sqlite3.connect(DB_PATH)
cursor = conn.cursor()

try:
    # Mevcut tablo yapısını kontrol et
    cursor.execute("PRAGMA table_info(newsletters)")
    columns = cursor.fetchall()
    print("📋 Current newsletters table structure:")
    for col in columns:
        print(f"   {col[1]}: {col[2]}")
    
    # image kolonunun tipini kontrol et
    image_col = next((c for c in columns if c[1] == 'image'), None)
    if image_col:
        print(f"\n🔍 Current image column type: {image_col[2]}")
        
        # SQLite'da kolon tipi değiştirmek için tabloyu yeniden oluştur
        print("\n🔄 Migrating...")
        
        # 1. Yeni tablo oluştur (doğru şema ile)
        cursor.execute("""
            CREATE TABLE newsletters_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title VARCHAR(255) NOT NULL,
                content TEXT NOT NULL,
                author VARCHAR(100),
                category VARCHAR(50) DEFAULT 'Genel',
                image TEXT,
                is_published BOOLEAN DEFAULT 1,
                is_featured BOOLEAN DEFAULT 0,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # 2. Verileri kopyala
        cursor.execute("""
            INSERT INTO newsletters_new 
            SELECT id, title, content, author, category, 
                   CASE WHEN length(image) > 500 THEN substr(image, 1, 500) ELSE image END,
                   is_published, is_featured, created_at, updated_at 
            FROM newsletters
        """)
        
        # 3. Eski tabloyu sil
        cursor.execute("DROP TABLE newsletters")
        
        # 4. Yeni tabloyu yeniden adlandır
        cursor.execute("ALTER TABLE newsletters_new RENAME TO newsletters")
        
        conn.commit()
        print("✅ Migration completed successfully!")
        
        # Yeni yapıyı kontrol et
        cursor.execute("PRAGMA table_info(newsletters)")
        new_columns = cursor.fetchall()
        print("\n📋 New table structure:")
        for col in new_columns:
            print(f"   {col[1]}: {col[2]}")
            
    else:
        print("❌ image column not found")
        
except Exception as e:
    conn.rollback()
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
finally:
    conn.close()
