# -*- coding: utf-8 -*-
"""
QuranDataService - Serves multi-language Quran data from quran_data directory.

Directory structure:
  quran_data/<lang>/<edition>/surahs_metadata.json
  quran_data/<lang>/<edition>/text/<surah_number>.json
"""
import os
import json
import logging
from typing import Dict, List, Optional, Any
from functools import lru_cache

logger = logging.getLogger(__name__)


class QuranDataService:
    """
    Multi-language Quran data service.
    Reads from: uploads/quran_data/<lang>/<edition>/text/<surah>.json
    """

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.data_dir = os.path.join(base_dir, 'uploads', 'quran_data')
        self._editions_cache: Optional[List[Dict]] = None
        self._languages_cache: Optional[List[Dict]] = None
        self._surah_cache: Dict[str, Any] = {}  # key: "lang/edition/surah_no"
        self._metadata_cache: Dict[str, Any] = {}  # key: "lang/edition"

    def _get_zip(self):
        """Return zero-extraction ZipArchiveReader for quran_data.zip when local dir is absent."""
        if os.path.isdir(self.data_dir):
            return None
        try:
            from backend.services.hf_archive_store import get_archive
        except ImportError:
            from services.hf_archive_store import get_archive
        return get_archive('quran_data.zip')

    # ──────────────────────────────────────────────
    # Discovery: Languages & Editions
    # ──────────────────────────────────────────────

    def get_languages(self) -> List[Dict]:
        """Returns list of all available language codes with edition counts."""
        if self._languages_cache:
            return self._languages_cache

        languages = []
        if os.path.isdir(self.data_dir):
            for lang_code in sorted(os.listdir(self.data_dir)):
                lang_path = os.path.join(self.data_dir, lang_code)
                if os.path.isdir(lang_path):
                    editions = [
                        d for d in os.listdir(lang_path)
                        if os.path.isdir(os.path.join(lang_path, d))
                    ]
                    languages.append({
                        'language': lang_code,
                        'edition_count': len(editions),
                        'editions': sorted(editions)
                    })
        else:
            zf = self._get_zip()
            if not zf:
                logger.error(f"Quran data directory not found and HF archive unavailable: {self.data_dir}")
                return []
            for lang_code in zf.list_dirs('quran_data'):
                editions = zf.list_dirs(f'quran_data/{lang_code}')
                if editions:
                    languages.append({
                        'language': lang_code,
                        'edition_count': len(editions),
                        'editions': editions
                    })

        if languages:
            self._languages_cache = languages
        return languages

    def get_editions(self, language: Optional[str] = None) -> List[Dict]:
        """
        Returns all editions, optionally filtered by language.
        Each edition includes identifier, language, name, type, direction.
        """
        if self._editions_cache:
            editions = self._editions_cache
        else:
            editions = []
            if os.path.isdir(self.data_dir):
                for lang_code in sorted(os.listdir(self.data_dir)):
                    lang_path = os.path.join(self.data_dir, lang_code)
                    if not os.path.isdir(lang_path):
                        continue

                    for edition_name in sorted(os.listdir(lang_path)):
                        edition_path = os.path.join(lang_path, edition_name)
                        if not os.path.isdir(edition_path):
                            continue

                        edition_info = self._get_edition_info(lang_code, edition_name)
                        editions.append({
                            'language': lang_code,
                            'edition': edition_name,
                            'identifier': f"{lang_code}.{edition_name}",
                            'name': edition_info.get('name', edition_name),
                            'englishName': edition_info.get('englishName', edition_name),
                            'format': edition_info.get('format', 'text'),
                            'type': edition_info.get('type', 'translation'),
                            'direction': edition_info.get('direction', 'ltr')
                        })
            else:
                zf = self._get_zip()
                if not zf:
                    return []
                for lang_code in zf.list_dirs('quran_data'):
                    for edition_name in zf.list_dirs(f'quran_data/{lang_code}'):
                        edition_info = self._get_edition_info(lang_code, edition_name)
                        editions.append({
                            'language': lang_code,
                            'edition': edition_name,
                            'identifier': f"{lang_code}.{edition_name}",
                            'name': edition_info.get('name', edition_name),
                            'englishName': edition_info.get('englishName', edition_name),
                            'format': edition_info.get('format', 'text'),
                            'type': edition_info.get('type', 'translation'),
                            'direction': edition_info.get('direction', 'ltr')
                        })

            if editions:
                self._editions_cache = editions

        if language:
            return [e for e in editions if e['language'] == language]
        return editions

    def _get_surah_path(self, lang: str, edition: str, surah_no: int) -> Optional[str]:
        """Check text, timing-audio, or audio subdirectories for the JSON file."""
        base_edition_dir = os.path.join(self.data_dir, lang, edition)
        for sub_dir in ['text', 'timing-audio', 'audio']:
            path = os.path.join(base_edition_dir, sub_dir, f'{surah_no}.json')
            if os.path.exists(path):
                return path
        return None

    def _get_edition_info(self, lang: str, edition: str) -> Dict:
        """Get edition metadata from the first surah JSON file."""
        cache_key = f"{lang}/{edition}"
        if cache_key in self._metadata_cache:
            return self._metadata_cache[cache_key]

        info = {}
        surah_data = self._load_surah(lang, edition, 1)
        if isinstance(surah_data, dict):
            info = surah_data.get('edition', {})

        self._metadata_cache[cache_key] = info
        return info

    # ──────────────────────────────────────────────
    # Surah Metadata
    # ──────────────────────────────────────────────

    def get_surahs_metadata(self, lang: str, edition: str) -> Optional[List[Dict]]:
        """Returns the surahs metadata list for a specific edition."""
        metadata_path = os.path.join(self.data_dir, lang, edition, 'surahs_metadata.json')
        if os.path.exists(metadata_path):
            try:
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error reading surahs metadata: {e}")
                return None

        zf = self._get_zip()
        if zf:
            meta = zf.read_json(f'quran_data/{lang}/{edition}/surahs_metadata.json')
            if meta is not None:
                return meta

        return self._build_surahs_metadata(lang, edition)

    def _build_surahs_metadata(self, lang: str, edition: str) -> Optional[List[Dict]]:
        """Build surahs list from individual surah JSON files."""
        if not self._validate_edition_path(lang, edition):
            return None

        surahs = []
        for i in range(1, 115):
            surah_data = self._load_surah(lang, edition, i)
            if surah_data:
                surahs.append({
                    'number': surah_data.get('number', i),
                    'name': surah_data.get('name', ''),
                    'englishName': surah_data.get('englishName', ''),
                    'englishNameTranslation': surah_data.get('englishNameTranslation', ''),
                    'numberOfAyahs': surah_data.get('numberOfAyahs', 0),
                    'revelationType': surah_data.get('revelationType', '')
                })
        return surahs if surahs else None

    # ──────────────────────────────────────────────
    # Surah & Ayah Data
    # ──────────────────────────────────────────────

    def _load_surah(self, lang: str, edition: str, surah_no: int) -> Optional[Dict]:
        """Load and cache a single surah JSON file."""
        cache_key = f"{lang}/{edition}/{surah_no}"
        if cache_key in self._surah_cache:
            return self._surah_cache[cache_key]

        data = None
        surah_path = self._get_surah_path(lang, edition, surah_no)
        if surah_path:
            try:
                with open(surah_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except Exception as e:
                logger.error(f"Error loading surah {surah_no} from {lang}/{edition}: {e}")
                return None
        else:
            zf = self._get_zip()
            if zf:
                for sub_dir in ('text', 'timing-audio', 'audio'):
                    arc = f'quran_data/{lang}/{edition}/{sub_dir}/{surah_no}.json'
                    if zf.exists(arc):
                        data = zf.read_json(arc)
                        break

        if data is not None:
            if len(self._surah_cache) > 512:
                self._surah_cache.clear()
            self._surah_cache[cache_key] = data
        return data

    def get_surah(self, lang: str, edition: str, surah_no: int) -> Optional[Dict]:
        """
        Returns full surah data (metadata + ayahs) for a specific edition.
        Returns None if not found.
        """
        if not self._validate_edition_path(lang, edition):
            return None
        if surah_no < 1 or surah_no > 114:
            return None
        return self._load_surah(lang, edition, surah_no)

    def get_ayah(self, lang: str, edition: str, surah_no: int, ayah_no: int) -> Optional[Dict]:
        """
        Returns a SINGLE ayah from a specific edition.
        Example: get_ayah('ar', 'jalalayn', 1, 4) → Fatiha 4th verse from Jalalayn
        """
        surah_data = self.get_surah(lang, edition, surah_no)
        if not surah_data:
            return None

        ayahs = surah_data.get('ayahs', [])
        for ayah in ayahs:
            if ayah.get('numberInSurah') == ayah_no:
                return {
                    'surah': {
                        'number': surah_data.get('number'),
                        'name': surah_data.get('name'),
                        'englishName': surah_data.get('englishName')
                    },
                    'ayah': ayah,
                    'edition': surah_data.get('edition', {})
                }
        return None

    def get_juz(self, lang: str, edition: str, juz_no: int) -> Optional[List[Dict]]:
        """Returns all ayahs belonging to a specific juz across all surahs."""
        if not self._validate_edition_path(lang, edition):
            return None
        if juz_no < 1 or juz_no > 30:
            return None

        results = []
        for surah_no in range(1, 115):
            surah_data = self._load_surah(lang, edition, surah_no)
            if not surah_data:
                continue
            for ayah in surah_data.get('ayahs', []):
                if ayah.get('juz') == juz_no:
                    results.append({
                        'surah_number': surah_data.get('number'),
                        'surah_name': surah_data.get('englishName'),
                        **ayah
                    })
        return results if results else None

    def get_page(self, lang: str, edition: str, page_no: int) -> Optional[List[Dict]]:
        """Returns all ayahs belonging to a specific page across all surahs."""
        if not self._validate_edition_path(lang, edition):
            return None
        if page_no < 1 or page_no > 604:
            return None

        results = []
        for surah_no in range(1, 115):
            surah_data = self._load_surah(lang, edition, surah_no)
            if not surah_data:
                continue
            for ayah in surah_data.get('ayahs', []):
                if ayah.get('page') == page_no:
                    results.append({
                        'surah_number': surah_data.get('number'),
                        'surah_name': surah_data.get('englishName'),
                        **ayah
                    })
        return results if results else None

    def search(self, lang: str, edition: str, query: str, limit: int = 50) -> List[Dict]:
        """
        Searches for a query string within ayah texts of a specific edition.
        Returns matching ayahs with surah context.
        """
        if not self._validate_edition_path(lang, edition):
            return []
        if not query or len(query.strip()) < 2:
            return []

        query_lower = query.lower().strip()
        results = []

        for surah_no in range(1, 115):
            surah_data = self._load_surah(lang, edition, surah_no)
            if not surah_data:
                continue
            for ayah in surah_data.get('ayahs', []):
                text = ayah.get('text', '')
                if query_lower in text.lower():
                    results.append({
                        'surah_number': surah_data.get('number'),
                        'surah_name': surah_data.get('englishName'),
                        'surah_name_arabic': surah_data.get('name'),
                        **ayah
                    })
                    if len(results) >= limit:
                        return results
        return results

    # ──────────────────────────────────────────────
    # Batch & Multi-Edition
    # ──────────────────────────────────────────────

    def get_ayah_multi_edition(
        self, editions: List[str], surah_no: int, ayah_no: int
    ) -> List[Dict]:
        """
        Returns the same ayah from multiple editions.
        editions: list of "lang.edition" identifiers (e.g., ["ar.jalalayn", "tr.diyanet"])
        """
        results = []
        for edition_id in editions:
            parts = edition_id.split('.', 1)
            if len(parts) != 2:
                continue
            lang, edition = parts
            ayah_data = self.get_ayah(lang, edition, surah_no, ayah_no)
            if ayah_data:
                results.append(ayah_data)
        return results

    def get_batch_ayahs(self, lang: str, edition: str, requests: List[Dict]) -> List[Dict]:
        """
        Returns multiple ayahs from a single edition.
        requests: [{"surah": 1, "ayah": 4}, {"surah": 2, "ayah": 255}, ...]
        """
        results = []
        for req in requests:
            surah_no = req.get('surah')
            ayah_no = req.get('ayah')
            if surah_no and ayah_no:
                ayah_data = self.get_ayah(lang, edition, surah_no, ayah_no)
                if ayah_data:
                    results.append(ayah_data)
        return results

    # ──────────────────────────────────────────────
    # Validation & Stats
    # ──────────────────────────────────────────────

    def _validate_edition_path(self, lang: str, edition: str) -> bool:
        """Check if the edition directory exists locally or in HF quran_data.zip."""
        edition_path = os.path.join(self.data_dir, lang, edition)
        if os.path.isdir(edition_path):
            return True
        zf = self._get_zip()
        return bool(zf and zf.dir_exists(f'quran_data/{lang}/{edition}'))

    def edition_exists(self, lang: str, edition: str) -> bool:
        """Public method to check if an edition exists."""
        return self._validate_edition_path(lang, edition)

    def get_stats(self) -> Dict:
        """Returns statistics about available data."""
        languages = self.get_languages()
        total_editions = sum(l['edition_count'] for l in languages)
        return {
            'total_languages': len(languages),
            'total_editions': total_editions,
            'languages': [l['language'] for l in languages]
        }
