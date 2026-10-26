#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Diyanet Kur'an Yolu Tefsiri - Eksik Ayet Tamamlama Scripti
Bu script, tefsir dosyalarındaki (text/*.json) eksik veya boş olan ayetleri tarar
ve bunların yerine Diyanet mealini (translation) yerleştirir.
"""

import os
import json

# Ayet sayıları listesi
AYAH_COUNTS = [
    7, 286, 200, 176, 120, 165, 206, 75, 129, 109, 123, 111, 43, 52, 99, 128, 111, 110, 98, 135,
    112, 78, 118, 64, 77, 227, 93, 88, 69, 60, 34, 30, 73, 54, 45, 83, 182, 88, 75, 85,
    54, 53, 89, 59, 37, 35, 38, 29, 18, 45, 60, 49, 62, 55, 78, 96, 29, 22, 24, 13,
    14, 11, 11, 18, 12, 12, 30, 52, 52, 44, 28, 28, 20, 56, 40, 31, 50, 40, 46, 42,
    29, 19, 36, 25, 22, 17, 19, 26, 30, 20, 15, 21, 11, 8, 8, 19, 5, 8, 8, 11,
    11, 8, 3, 9, 5, 4, 7, 3, 6, 3, 5, 4, 5, 6
]

BASE_DIR = '/home/veysitasci/Masaüstü/backend'
TAFSIR_DIR = os.path.join(BASE_DIR, 'uploads', 'tefsir', 'tr', 'diyanet_kuranyolu', 'text')
MEAL_DIR = os.path.join(BASE_DIR, 'uploads', 'quran_data', 'tr', 'diyanet', 'text')

def load_meal_dict(surah):
    """Surenin meal metinlerini sözlük olarak yükler: {ayah_num: text}"""
    meal_path = os.path.join(MEAL_DIR, f"{surah}.json")
    if not os.path.exists(meal_path):
        return {}
    
    try:
        with open(meal_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            ayahs = data.get('ayahs', [])
            return {int(item['numberInSurah']): item['text'] for item in ayahs if 'numberInSurah' in item}
    except Exception as e:
        print(f"  ⚠ Sure {surah} meali yüklenirken hata oluştu: {e}")
        return {}

def fill_missing_tafsirs():
    print("=" * 60)
    print("Diyanet Kur'an Yolu Tefsiri - Eksik Ayet Tamamlama")
    print("=" * 60)
    
    os.makedirs(TAFSIR_DIR, exist_ok=True)
    
    total_filled = 0
    
    for surah in range(1, 115):
        expected_count = AYAH_COUNTS[surah - 1]
        tafsir_path = os.path.join(TAFSIR_DIR, f"{surah}.json")
        
        # Mevcut tefsirleri yükle
        existing_tafsirs = {}
        if os.path.exists(tafsir_path):
            try:
                with open(tafsir_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    ayahs = data.get('ayahs', [])
                    # Text boş veya null ise eksik kabul et
                    for item in ayahs:
                        ayah_num = int(item['ayah'])
                        text = item.get('text', '')
                        if text and text.strip():
                            existing_tafsirs[ayah_num] = text.strip()
            except Exception as e:
                print(f"  ⚠ Sure {surah} tefsir dosyası okunamadı (yeniden oluşturulacak): {e}")
        
        # Diyanet mealini yerel dosyadan yükle
        meals = load_meal_dict(surah)
        
        updated_ayahs = []
        filled_in_surah = 0
        
        for ayah in range(1, expected_count + 1):
            if ayah in existing_tafsirs:
                updated_ayahs.append({
                    "ayah": ayah,
                    "surah": surah,
                    "text": existing_tafsirs[ayah]
                })
            else:
                # Eksik olan ayet için meali yerleştir
                meal_text = meals.get(ayah, "")
                updated_ayahs.append({
                    "ayah": ayah,
                    "surah": surah,
                    "text": meal_text
                })
                filled_in_surah += 1
                total_filled += 1
        
        # Sıralı kaydet
        updated_ayahs.sort(key=lambda x: x['ayah'])
        
        with open(tafsir_path, 'w', encoding='utf-8') as f:
            json.dump({"ayahs": updated_ayahs}, f, ensure_ascii=False, indent=4)
            
        if filled_in_surah > 0:
            print(f"  ✓ Sure {surah}: {filled_in_surah} adet eksik/boş tefsir meal ile tamamlandı.")
            
    print("\n" + "=" * 60)
    print(f"Tamamlama işlemi bitti! Toplam {total_filled} ayet meal ile dolduruldu.")
    print("=" * 60)

if __name__ == "__main__":
    fill_missing_tafsirs()
