# -*- coding: utf-8 -*-
"""
Unsplash Service - Kilit ekranı görselleri için Unsplash API entegrasyonu
"""
import os
import requests
import uuid
from datetime import datetime
from PIL import Image
import io


class UnsplashService:
    """Unsplash API servisi"""
    
    def __init__(self):
        self.access_key = os.environ.get('UNSPLASH_ACCESS_KEY')
        self.base_url = 'https://api.unsplash.com'
        
    def is_configured(self):
        """API key yapılandırılmış mı kontrol et"""
        return bool(self.access_key)
    
    def search_photos(self, query='islamic architecture', per_page=10, orientation='portrait'):
        """Unsplash'tan fotoğraf ara"""
        if not self.is_configured():
            raise ValueError("UNSPLASH_ACCESS_KEY not configured")
        
        url = f"{self.base_url}/search/photos"
        params = {
            'query': query,
            'per_page': per_page,
            'orientation': orientation,
            'client_id': self.access_key
        }
        
        try:
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            return data.get('results', [])
        except requests.RequestException as e:
            raise Exception(f"Unsplash API error: {str(e)}")
    
    def download_image(self, url, filename):
        """Görseli indir ve kaydet"""
        try:
            response = requests.get(url, timeout=15)
            response.raise_for_status()
            
            # Görseli bellekte aç
            img = Image.open(io.BytesIO(response.content))
            
            # Görsel bilgileri
            width, height = img.size
            
            return {
                'image': img,
                'width': width,
                'height': height,
                'format': img.format
            }
        except Exception as e:
            raise Exception(f"Image download error: {str(e)}")
    
    def save_image(self, img, filename, upload_dir='uploads/lock_screens'):
        """Görseli diske kaydet"""
        try:
            # Klasörü oluştur
            os.makedirs(upload_dir, exist_ok=True)
            
            # Dosya yolu
            filepath = os.path.join(upload_dir, filename)
            
            # Görseli RGB moduna dönüştür (JPEG uyumluluğu ve şeffaflık giderimi için)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Görseli kaydet (JPEG formatında, kalite 85)
            img.save(filepath, 'JPEG', quality=85, optimize=True)
            
            return filepath
        except Exception as e:
            raise Exception(f"Image save error: {str(e)}")
    
    def generate_filename(self, unsplash_id):
        """Benzersiz dosya adı oluştur"""
        return f"{unsplash_id}_{uuid.uuid4().hex[:8]}.jpg"
    
    def fetch_and_save_images(self, query='islamic architecture', count=5, category='islamic'):
        """Unsplash'tan görseller çek, indir ve veritabanına kaydet"""
        from backend.extensions import db
        from backend.models.lock_screen_image import LockScreenImage
        
        if not self.is_configured():
            raise ValueError("UNSPLASH_ACCESS_KEY not configured")
        
        # Görselleri ara
        photos = self.search_photos(query=query, per_page=count, orientation='portrait')
        
        saved_images = []
        
        for photo in photos:
            try:
                unsplash_id = photo.get('id')
                urls = photo.get('urls', {})
                regular_url = urls.get('regular')
                
                if not regular_url:
                    continue
                
                # Zaten kayıtlı mı kontrol et
                existing = LockScreenImage.query.filter_by(unsplash_id=unsplash_id).first()
                if existing:
                    saved_images.append(existing)
                    continue
                
                # Dosya adı oluştur
                filename = self.generate_filename(unsplash_id)
                
                # Görseli indir
                img_data = self.download_image(regular_url, filename)
                
                # Görseli kaydet
                self.save_image(img_data['image'], filename)
                
                # Veritabanına kaydet
                lock_screen_image = LockScreenImage(
                    filename=filename,
                    original_url=regular_url,
                    unsplash_id=unsplash_id,
                    category=category,
                    width=img_data['width'],
                    height=img_data['height'],
                    blur_hash=photo.get('blur_hash'),
                    photographer=photo.get('user', {}).get('name'),
                    photographer_url=photo.get('user', {}).get('links', {}).get('html'),
                    downloaded_at=datetime.utcnow()
                )
                
                db.session.add(lock_screen_image)
                saved_images.append(lock_screen_image)
                
            except Exception as e:
                print(f"Error processing photo {unsplash_id}: {e}")
                continue
        
        # Commit
        if saved_images:
            db.session.commit()
        
        return saved_images


# Singleton instance
unsplash_service = UnsplashService()


def seed_initial_lock_screen_images():
    """
    İlk başlangıçta otomatik 50 görsel çek
    Veritabanında görsel yoksa çalışır
    """
    from backend.extensions import db
    from backend.models.lock_screen_image import LockScreenImage
    
    try:
        # Zaten görsel var mı kontrol et
        existing_count = LockScreenImage.query.filter_by(is_active=True).count()
        if existing_count >= 50:
            print(f"[Seeder] Zaten {existing_count} görsel var, çekme atlanıyor")
            return
        
        print(f"[Seeder] İlk görseller çekiliyor... (Mevcut: {existing_count})")
        
        # 50 görsel çek - farklı kategorilerden
        categories = ['islamic', 'nature', 'minimal']
        images_per_category = 17  # 51 görsel toplam
        
        for category in categories:
            query_map = {
                'islamic': 'islamic architecture mosque',
                'nature': 'nature landscape beautiful',
                'minimal': 'minimalist background clean'
            }
            
            try:
                images = unsplash_service.fetch_and_save_images(
                    query=query_map[category],
                    count=images_per_category,
                    category=category
                )
                print(f"[Seeder] {category}: {len(images)} görsel çekildi")
            except Exception as e:
                print(f"[Seeder] {category} kategorisinde hata: {e}")
                continue
        
        total = LockScreenImage.query.filter_by(is_active=True).count()
        print(f"[Seeder] Toplam {total} görsel çekildi")
        
    except Exception as e:
        print(f"[Seeder] Hata: {e}")




