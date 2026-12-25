# -*- coding: utf-8 -*-
"""
Quran Service - Serves data from local ayetler.json
"""
import os
import json
import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

class QuranService:
    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.json_path = os.path.join(base_dir, 'uploads', 'quran_text', 'ayetler.json')
        self._data = None
        self._surahs_list = None

    def _build_from_quran_data(self) -> Dict[str, List[Dict]]:
        """Fallback: builds ayah dictionary from uploads/quran_data if ayetler.json is absent"""
        quran_data_dir = os.path.join(self.base_dir, 'uploads', 'quran_data')
        tr_dir = os.path.join(quran_data_dir, 'tr', 'diyanet', 'text')
        ar_dir = os.path.join(quran_data_dir, 'ar', 'quran-uthmani', 'text')
        if not os.path.exists(ar_dir):
            ar_dir = os.path.join(quran_data_dir, 'ar', 'quran-simple', 'text')
        en_dir = os.path.join(quran_data_dir, 'en', 'asad', 'text')
        if not os.path.exists(en_dir):
            en_dir = os.path.join(quran_data_dir, 'en', 'yusufali', 'text')

        if not os.path.exists(tr_dir):
            return {}

        result = {}
        overall_idx = 1
        for s_num in range(1, 115):
            tr_file = os.path.join(tr_dir, f"{s_num}.json")
            if not os.path.exists(tr_file):
                continue
            with open(tr_file, 'r', encoding='utf-8') as f:
                tr_data = json.load(f)

            ar_data = {}
            ar_file = os.path.join(ar_dir, f"{s_num}.json")
            if os.path.exists(ar_file):
                try:
                    with open(ar_file, 'r', encoding='utf-8') as f:
                        ar_data = json.load(f)
                except Exception:
                    ar_data = {}

            en_data = {}
            en_file = os.path.join(en_dir, f"{s_num}.json")
            if os.path.exists(en_file):
                try:
                    with open(en_file, 'r', encoding='utf-8') as f:
                        en_data = json.load(f)
                except Exception:
                    en_data = {}

            ar_ayahs = {a.get('numberInSurah'): a.get('text', '') for a in ar_data.get('ayahs', [])}
            en_ayahs = {a.get('numberInSurah'): a.get('text', '') for a in en_data.get('ayahs', [])}

            surah_name = tr_data.get('name') or tr_data.get('englishName', '')
            total_verses = tr_data.get('numberOfAyahs', len(tr_data.get('ayahs', [])))
            rev_type = tr_data.get('revelationType', 'Meccan')

            ayah_list = []
            for a in tr_data.get('ayahs', []):
                v_num = a.get('numberInSurah', 1)
                ayah_list.append({
                    'surah': surah_name,
                    'verse': v_num,
                    'arabic': ar_ayahs.get(v_num, ''),
                    'turkish': a.get('text', ''),
                    'english': en_ayahs.get(v_num, ''),
                    'juz': a.get('juz', 1),
                    'hizb': a.get('hizbQuarter', 0),
                    'page': a.get('page', 1),
                    'type': 'Mekke' if rev_type == 'Meccan' else 'Medine',
                    'order': s_num,
                    'total_verses': total_verses,
                    'index': a.get('number', overall_idx)
                })
                overall_idx += 1
            result[str(s_num)] = ayah_list
        return result

    def _load_data(self):
        if self._data is None or not self._data:
            try:
                if os.path.exists(self.json_path):
                    with open(self.json_path, 'r', encoding='utf-8') as f:
                        self._data = json.load(f)
                    logger.info("Quran data loaded successfully from ayetler.json")
                    return self._data

                # Try autonomous Hugging Face / CDN fallback for quran_text/ayetler.json
                try:
                    try:
                        from backend.services.hf_archive_store import load_upload_json
                    except ImportError:
                        from services.hf_archive_store import load_upload_json
                    remote_data = load_upload_json('quran_text/ayetler.json', local_base_dir=self.base_dir, cache_in_memory=False)
                    if remote_data:
                        self._data = remote_data
                        logger.info(f"Quran data loaded from Hugging Face (ayetler.json, {len(self._data)} surahs)")
                        return self._data
                except Exception as hf_err:
                    logger.warning(f"HF fallback for ayetler.json failed: {hf_err}")

                logger.warning(f"Quran data file not found at {self.json_path}, attempting fallback to quran_data...")
                self._data = self._build_from_quran_data()
                if self._data:
                    logger.info(f"Quran data constructed successfully from fallback ({len(self._data)} surahs)")
                    try:
                        os.makedirs(os.path.dirname(self.json_path), exist_ok=True)
                        with open(self.json_path, 'w', encoding='utf-8') as f:
                            json.dump(self._data, f, ensure_ascii=False)
                        logger.info(f"Generated and cached {self.json_path}")
                    except Exception as we:
                        logger.warning(f"Could not persist fallback ayetler.json: {we}")
                else:
                    logger.error(f"Quran data file not found: {self.json_path} and fallback unavailable")
                    self._data = {}
            except Exception as e:
                logger.error(f"Error loading Quran data: {e}")
                self._data = {}
        return self._data

    def get_surahs(self) -> List[Dict]:
        """Returns a list of all surahs with basic info"""
        data = self._load_data()
        if not self._surahs_list:
            surahs = []
            for surah_id, ayahs in data.items():
                if ayahs and len(ayahs) > 0:
                    first_ayah = ayahs[0]
                    surahs.append({
                        'id': int(surah_id),
                        'name': first_ayah.get('surah'),
                        'total_verses': first_ayah.get('total_verses'),
                        'type': first_ayah.get('type')
                    })
            self._surahs_list = sorted(surahs, key=lambda x: x['id'])
        return self._surahs_list

    def get_surah_ayahs(self, surah_id: int) -> List[Dict]:
        """Returns all ayahs for a specific surah"""
        data = self._load_data()
        return data.get(str(surah_id), [])

    def get_juz_ayahs(self, juz_id: int) -> List[Dict]:
        """Returns all ayahs for a specific juz"""
        data = self._load_data()
        result = []
        for surah_ayahs in data.values():
            for ayah in surah_ayahs:
                if ayah.get('juz') == juz_id:
                    result.append(ayah)
        return result

    def get_page_ayahs(self, page_id: int) -> List[Dict]:
        """Returns all ayahs for a specific page"""
        data = self._load_data()
        result = []
        for surah_ayahs in data.values():
            for ayah in surah_ayahs:
                if ayah.get('page') == page_id:
                    result.append(ayah)
        return result

    def search(self, query: str, lang: str = 'turkish') -> List[Dict]:
        """Searches text in ayahs"""
        data = self._load_data()
        query = query.lower()
        results = []
        
        field = 'turkish' if lang == 'turkish' else 'english'
        
        for surah_ayahs in data.values():
            for ayah in surah_ayahs:
                text = ayah.get(field, '').lower()
                if query in text:
                    results.append(ayah)
        
        return results

    def get_ayah(self, surah_id: int, ayah_no: int) -> Optional[Dict]:
        """Returns a specific ayah"""
        data = self._load_data()
        surah_ayahs = data.get(str(surah_id), [])
        for ayah in surah_ayahs:
            if ayah.get('verse') == ayah_no:
                return ayah
        return None

    def get_ayahs_batch(self, batch_requests: List) -> List[Dict]:
        """
        Returns multiple ayahs based on a list of requests.
        Accepts both formats:
        - List of dicts: [{'surah': 1, 'verse': 1}, {'surah': 2, 'verse': 5}]
        - List of lists: [[1, 1], [1, 2], [2, 5]] (surah, verse pairs)
        """
        data = self._load_data()
        result = []
        for req in batch_requests:
            # Handle both dict and list formats
            if isinstance(req, dict):
                s_id = str(req.get('surah'))
                v_no = req.get('verse')
            elif isinstance(req, (list, tuple)) and len(req) >= 2:
                s_id = str(req[0])
                v_no = req[1]
            else:
                logger.warning(f"Invalid batch request format: {req}")
                continue
            
            if s_id in data:
                for ayah in data[s_id]:
                    if ayah.get('verse') == v_no:
                        result.append(ayah)
                        break
        return result

    def get_all_ayahs(self) -> List[Dict]:
        """Returns all ayahs from all surahs"""
        data = self._load_data()
        all_ayahs = []
        for surah_ayahs in data.values():
            all_ayahs.extend(surah_ayahs)
        return all_ayahs
