# -*- coding: utf-8 -*-
"""
Kuran Ayet Bazlı Audio Servisi
Her ayet için ayrı MP3 dosyasının yolunu ve bilgilerini sağlar
"""
import os
import json
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class QuranAyetAudioService:
    """Ayet bazlı audio dosyalarını yöneten servis"""
    
    def __init__(self, base_dir: str):
        """
        Args:
            base_dir: Backend'in root dizini (örn: /home/ubuntu/backend)
        """
        self.base_dir = base_dir
        self.timing_audio_dir = os.path.join(base_dir, 'uploads', 'quran-audio', 'timing_audio')
    
    def get_ayet_audio_info(self, sure_no: int) -> Optional[Dict]:
        """
        Belirli bir sure için tüm ayetlerin audio bilgilerini döndür
        
        Args:
            sure_no: Sure numarası (1-114)
            
        Returns:
            {
                'index': '001',
                'count': 7,
                'verses': {
                    '1': {'file': '001.mp3', 'size': 27426, 'unit': '26,78 KB'},
                    '2': {'file': '002.mp3', 'size': 26773, 'unit': '26,15 KB'},
                    ...
                }
            }
        """
        try:
            # Sure numarasını 3 haneli formata çevir (001, 002, ...)
            sure_str = f"{sure_no:03d}"
            
            # JSON dosyası yolu
            json_file = os.path.join(self.timing_audio_dir, sure_str, 'index.json')
            
            if not os.path.exists(json_file):
                logger.warning(f"Ayet audio JSON bulunamadı: {json_file}")
                return None
            
            # JSON'ı oku
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Veriyi yeniden yapılandır (verse_1 -> 1, verse_2 -> 2, ...)
            verses = {}
            verse_data = data.get('verse', {})
            
            for key, value in verse_data.items():
                # verse_1 -> 1
                verse_no = key.replace('verse_', '')
                verses[verse_no] = value
            
            return {
                'index': data.get('index', sure_str),
                'count': data.get('count', len(verses)),
                'verses': verses
            }
            
        except Exception as e:
            logger.error(f"Ayet audio info hatası (Sure {sure_no}): {e}")
            return None
    
    def get_ayet_audio_path(self, sure_no: int, ayet_no: int) -> Optional[str]:
        """
        Belirli bir ayet için MP3 dosyasının yolunu döndür
        
        Args:
            sure_no: Sure numarası (1-114)
            ayet_no: Ayet numarası
            
        Returns:
            MP3 dosyasının tam yolu veya None
        """
        try:
            sure_str = f"{sure_no:03d}"
            ayet_str = f"{ayet_no:03d}"
            
            # MP3 dosyası yolu
            mp3_file = os.path.join(
                self.timing_audio_dir,
                sure_str,
                f"{ayet_str}.mp3"
            )
            
            if os.path.exists(mp3_file):
                return mp3_file
            else:
                logger.warning(f"Ayet MP3 bulunamadı: {mp3_file}")
                return None
                
        except Exception as e:
            logger.error(f"Ayet audio path hatası (Sure {sure_no}, Ayet {ayet_no}): {e}")
            return None
    
    def check_ayet_audio_exists(self, sure_no: int, ayet_no: int) -> bool:
        """
        Belirli bir ayetin MP3 dosyasının var olup olmadığını kontrol et
        """
        return self.get_ayet_audio_path(sure_no, ayet_no) is not None
    
    def get_sure_ayet_count(self, sure_no: int) -> int:
        """
        Belirli bir surenin toplam ayet sayısını döndür
        """
        info = self.get_ayet_audio_info(sure_no)
        return info['count'] if info else 0
    
    def get_all_sures_ayet_audio_status(self) -> Dict[str, Dict]:
        """
        Tüm surelerin ayet audio durumunu döndür
        
        Returns:
            {
                '1': {'available': True, 'count': 7},
                '2': {'available': True, 'count': 286},
                ...
            }
        """
        status = {}
        
        for sure_no in range(1, 115):  # 114 sure
            info = self.get_ayet_audio_info(sure_no)
            
            if info:
                status[str(sure_no)] = {
                    'available': True,
                    'count': info['count']
                }
            else:
                status[str(sure_no)] = {
                    'available': False,
                    'count': 0
                }
        
        return status
    
    def get_ayet_audio_url(self, sure_no: int, ayet_no: int, base_url: str) -> Optional[str]:
        """
        Belirli bir ayet için API URL'ini döndür
        
        Args:
            sure_no: Sure numarası
            ayet_no: Ayet numarası  
            base_url: API base URL (örn: https://api.example.com)
            
        Returns:
            Full audio URL (örn: https://api.example.com/api/quran/ayet-audio/1/1)
        """
        if not self.check_ayet_audio_exists(sure_no, ayet_no):
            return None
        
        return f"{base_url}/api/quran/ayet-audio/{sure_no}/{ayet_no}"

