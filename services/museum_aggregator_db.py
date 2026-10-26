# -*- coding: utf-8 -*-
"""
Museum Aggregator Service with Database Integration
Multi-provider lazy-loading, parallel fetching and AI translations
"""
import os
import json
import logging
import requests
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from backend.extensions import db

logger = logging.getLogger(__name__)

class MuseumItem(db.Model):
    __tablename__ = 'museum_items'
    id = db.Column(db.String(100), primary_key=True)  # e.g. 'met_12345', 'rijks_hash'
    title = db.Column(db.Text, nullable=False)
    title_en = db.Column(db.Text, nullable=True)
    artist = db.Column(db.Text, nullable=True)
    date = db.Column(db.String(250), nullable=True)
    image_url = db.Column(db.Text, nullable=True)
    source = db.Column(db.String(100), nullable=False)  # 'The Met', 'Rijksmuseum', etc.
    category = db.Column(db.String(100), nullable=True)  # 'islamic', 'ottoman', etc.
    culture = db.Column(db.String(250), nullable=True)
    period = db.Column(db.String(250), nullable=True)
    medium = db.Column(db.Text, nullable=True)
    dimensions = db.Column(db.Text, nullable=True)
    is360 = db.Column('is_360_view', db.Boolean, default=False)
    is_panorama = db.Column(db.Boolean, default=False)
    fetched_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Enriched fields
    description = db.Column(db.Text, nullable=True)
    historical_context = db.Column(db.Text, nullable=True)
    fun_fact = db.Column(db.Text, nullable=True)
    artist_bio = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'titleEn': self.title_en,
            'artist': self.artist or 'Bilinmiyor',
            'date': self.date or 'Bilinmiyor',
            'imageUrl': self.image_url,
            'source': self.source,
            'category': self.category,
            'culture': self.culture,
            'period': self.period,
            'medium': self.medium,
            'dimensions': self.dimensions,
            'is360': self.is360,
            'isPanorama': self.is_panorama,
            'fetchedAt': self.fetched_at.isoformat() if self.fetched_at else None,
            'lastUpdated': self.last_updated.isoformat() if self.last_updated else None,
            'description': self.description,
            'historicalContext': self.historical_context,
            'funFact': self.fun_fact,
            'artistBio': self.artist_bio
        }

class MuseumDataFetchLog(db.Model):
    __tablename__ = 'museum_data_fetch_logs'
    id = db.Column(db.Integer, primary_key=True)
    query_str = db.Column(db.String(250), nullable=False)
    fetched_count = db.Column(db.Integer, default=0)
    fetched_at = db.Column(db.DateTime, default=datetime.utcnow)


class MuseumAggregatorWithDB:
    def __init__(self):
        self.sources = ['The Met', 'Rijksmuseum', 'Harvard Art Museums', 'Art Institute of Chicago', 'Cleveland Museum of Art']
        self._initialized = False
        self._ensure_initialized()

    def _ensure_initialized(self):
        if self._initialized:
            return
        try:
            from flask import has_app_context
            if has_app_context():
                try:
                    db.create_all()
                except Exception as e:
                    logger.error(f"Error creating tables in MuseumAggregatorWithDB init: {e}")
                self._run_migrations()
                self._initialized = True
            else:
                logger.debug("MuseumAggregatorWithDB: Working outside of application context. Initialization deferred.")
        except Exception as e:
            logger.debug(f"MuseumAggregatorWithDB deferral info: {e}")

    def _run_migrations(self):
        """PostgreSQL'deki mevcut museum_items tablosuna eksik kolonları ekler."""
        migrations = [
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS date VARCHAR(250)",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS title_en TEXT",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS is_360_view BOOLEAN DEFAULT FALSE",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS is_panorama BOOLEAN DEFAULT FALSE",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS last_updated TIMESTAMP DEFAULT NOW()",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS fetched_at TIMESTAMP DEFAULT NOW()",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS medium TEXT",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS dimensions TEXT",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS period VARCHAR(250)",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS culture VARCHAR(250)",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS category VARCHAR(100)",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS description TEXT",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS historical_context TEXT",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS fun_fact TEXT",
            "ALTER TABLE museum_items ADD COLUMN IF NOT EXISTS artist_bio TEXT",
            "ALTER TABLE museum_items ALTER COLUMN api_source DROP NOT NULL;",
        ]
        for sql in migrations:
            try:
                with db.engine.begin() as conn:
                    conn.execute(db.text(sql))
            except Exception as col_err:
                # Kolon zaten varsa veya tablo yoksa sessizce geç
                logger.debug(f"Migration skipped for SQL '{sql}': {col_err}")
        logger.info("✅ Museum DB migrations applied successfully")

    def get_available_sources(self):
        self._ensure_initialized()
        return self.sources

    def clear_cache(self):
        self._ensure_initialized()
        try:
            db.session.query(MuseumItem).delete()
            db.session.query(MuseumDataFetchLog).delete()
            db.session.commit()
            logger.info("Museum database cache cleared successfully")
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error clearing cache: {e}")

    def get_db_stats(self):
        self._ensure_initialized()
        try:
            total_items = db.session.query(MuseumItem).count()
            
            # Count by category
            categories = db.session.query(MuseumItem.category, db.func.count(MuseumItem.id)).group_by(MuseumItem.category).all()
            by_category = {cat: count for cat, count in categories if cat}
            
            # Count by source
            sources = db.session.query(MuseumItem.source, db.func.count(MuseumItem.id)).group_by(MuseumItem.source).all()
            by_source = {src: count for src, count in sources if src}
            
            return {
                'totalItems': total_items,
                'byCategory': by_category,
                'bySource': by_source
            }
        except Exception as e:
            logger.error(f"Error getting DB stats: {e}")
            return {
                'totalItems': 0,
                'byCategory': {},
                'bySource': {}
            }

    def count_items_in_db(self, category=None, culture=None):
        self._ensure_initialized()
        try:
            query = db.session.query(MuseumItem)
            if category:
                valid_categories = {'islamic', 'ottoman', 'calligraphy', 'architecture', 'ceramics', 'textiles', 'painting', 'sculpture', 'metalwork', 'renaissance', 'ancient_civilizations', 'modern_art', 'asian_art', 'african_art', 'european_classical', 'pre_columbian'}
                if category.lower() in valid_categories:
                    query = query.filter(MuseumItem.category == category.lower())
                else:
                    search_term = f"%{category}%"
                    query = query.filter(
                        db.or_(
                            MuseumItem.title.ilike(search_term),
                            MuseumItem.title_en.ilike(search_term),
                            MuseumItem.artist.ilike(search_term),
                            MuseumItem.culture.ilike(search_term)
                        )
                    )
            if culture:
                query = query.filter(MuseumItem.culture.ilike(f"%{culture}%"))
            return query.count()
        except Exception as e:
            logger.error(f"Error counting items in DB: {e}")
            return 0

    def _translate_batch(self, items):
        if not items:
            return
        from .translation_helper import translate_items_batch
        translate_items_batch(items)

    def get_items_from_db(self, category=None, culture=None, limit=20, offset=0, sort_by='relevance'):
        self._ensure_initialized()
        try:
            query = db.session.query(MuseumItem)
            if category:
                valid_categories = {'islamic', 'ottoman', 'calligraphy', 'architecture', 'ceramics', 'textiles', 'painting', 'sculpture', 'metalwork', 'renaissance', 'ancient_civilizations', 'modern_art', 'asian_art', 'african_art', 'european_classical', 'pre_columbian'}
                if category.lower() in valid_categories:
                    query = query.filter(MuseumItem.category == category.lower())
                else:
                    search_term = f"%{category}%"
                    query = query.filter(
                        db.or_(
                            MuseumItem.title.ilike(search_term),
                            MuseumItem.title_en.ilike(search_term),
                            MuseumItem.artist.ilike(search_term),
                            MuseumItem.culture.ilike(search_term)
                        )
                    )
            if culture:
                query = query.filter(MuseumItem.culture.ilike(f"%{culture}%"))
                
            # Apply sorting
            if sort_by == 'title':
                query = query.order_by(MuseumItem.title.asc())
            elif sort_by == 'date':
                query = query.order_by(MuseumItem.date.desc())
            elif sort_by == 'artist':
                query = query.order_by(MuseumItem.artist.asc())
            else:  # relevance / default
                query = query.order_by(MuseumItem.last_updated.desc())
                
            query = query.offset(offset).limit(limit)
            items = [item.to_dict() for item in query.all()]
            from .translation_helper import translate_items_batch
            return translate_items_batch(items)
        except Exception as e:
            logger.error(f"Error getting items from DB: {e}")
            return []

    def search_in_db(self, query_str=None, filters=None, limit=30):
        try:
            query = db.session.query(MuseumItem)
            if query_str:
                search_term = f"%{query_str}%"
                query = query.filter(
                    db.or_(
                        MuseumItem.title.ilike(search_term),
                        MuseumItem.title_en.ilike(search_term),
                        MuseumItem.artist.ilike(search_term),
                        MuseumItem.culture.ilike(search_term)
                    )
                )
            if filters:
                category = filters.get('category')
                culture = filters.get('culture')
                if category:
                    query = query.filter(MuseumItem.category == category)
                if culture:
                    query = query.filter(MuseumItem.culture.ilike(f"%{culture}%"))
                    
            query = query.limit(limit)
            items = [item.to_dict() for item in query.all()]
            from .translation_helper import translate_items_batch
            return translate_items_batch(items)
        except Exception as e:
            logger.error(f"Error searching in DB: {e}")
            return []

    def get_item_by_id(self, item_id, use_cache=True):
        self._ensure_initialized()
        if use_cache:
            try:
                db_item = db.session.query(MuseumItem).filter(MuseumItem.id == item_id).first()
                if db_item:
                    from .translation_helper import translate_item
                    return translate_item(db_item.to_dict())
            except Exception as e:
                logger.error(f"Error querying single item from DB: {e}")

        # Fetch from APIs based on ID prefix
        try:
            if item_id.startswith('met_'):
                oid = item_id.split('_', 1)[1]
                url = f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    image_url = data.get('primaryImageSmall') or data.get('primaryImage')
                    if image_url:
                        item = {
                            'id': item_id,
                            'title': data.get('title'),
                            'titleEn': data.get('title'),
                            'artist': data.get('artistDisplayName') or 'Bilinmiyor',
                            'date': data.get('objectDate') or 'Bilinmiyor',
                            'imageUrl': image_url,
                            'source': 'The Met',
                            'culture': data.get('culture'),
                            'period': data.get('period'),
                            'medium': data.get('medium'),
                            'dimensions': data.get('dimensions'),
                            'category': self._categorize_item(data.get('title') or '', data.get('medium') or '', data.get('culture') or '')
                        }
                        self._translate_batch([item])
                        self._save_item_to_db(item)
                        return item
                        
            elif item_id.startswith('rijks_'):
                obj_num = item_id.split('_', 1)[1]
                key = os.getenv('RIJKSMUSEUM_API_KEY', 'fpNLbbas')
                url = f"https://www.rijksmuseum.nl/api/nl/collection/{obj_num}?key={key}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    art = data.get('artObject') or {}
                    image_url = art.get('webImage', {}).get('url') if art.get('webImage') else None
                    if image_url:
                        item = {
                            'id': item_id,
                            'title': art.get('title'),
                            'titleEn': art.get('title'),
                            'artist': art.get('principalOrFirstMaker') or 'Bilinmiyor',
                            'date': art.get('dating', {}).get('presentingDate') or 'Bilinmiyor',
                            'imageUrl': image_url,
                            'source': 'Rijksmuseum',
                            'culture': 'Dutch',
                            'period': None,
                            'medium': art.get('physicalMedium'),
                            'dimensions': None,
                            'category': self._categorize_item(art.get('title') or '', art.get('description') or '', '')
                        }
                        self._translate_batch([item])
                        self._save_item_to_db(item)
                        return item

            elif item_id.startswith('harvard_'):
                oid = item_id.split('_', 1)[1]
                key = os.getenv('HARVARD_API_KEY', 'c6d88f60-d3ea-11e4-883a-d1668853f282')
                url = f"https://api.harvardartmuseums.org/object/{oid}?apikey={key}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    image_url = data.get('primaryimageurl')
                    if image_url:
                        artist = data.get('people', [{}])[0].get('name') if data.get('people') else None
                        item = {
                            'id': item_id,
                            'title': data.get('title'),
                            'titleEn': data.get('title'),
                            'artist': artist or 'Bilinmiyor',
                            'date': data.get('dated') or 'Bilinmiyor',
                            'imageUrl': image_url,
                            'source': 'Harvard Art Museums',
                            'culture': data.get('culture'),
                            'period': data.get('period'),
                            'medium': data.get('medium'),
                            'dimensions': data.get('dimensions'),
                            'category': self._categorize_item(data.get('title') or '', data.get('medium') or '', data.get('culture') or '')
                        }
                        self._translate_batch([item])
                        self._save_item_to_db(item)
                        return item

            elif item_id.startswith('artic_'):
                oid = item_id.split('_', 1)[1]
                url = f"https://api.artic.edu/api/v1/artworks/{oid}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json().get('data') or {}
                    image_id = data.get('image_id')
                    if image_id:
                        image_url = f"https://www.artic.edu/iiif/2/{image_id}/full/843,/0/default.jpg"
                        item = {
                            'id': item_id,
                            'title': data.get('title'),
                            'titleEn': data.get('title'),
                            'artist': data.get('artist_title') or 'Bilinmiyor',
                            'date': data.get('date_display') or 'Bilinmiyor',
                            'imageUrl': image_url,
                            'source': 'Art Institute of Chicago',
                            'culture': data.get('place_of_origin'),
                            'period': None,
                            'medium': data.get('medium_display'),
                            'dimensions': data.get('dimensions'),
                            'category': self._categorize_item(data.get('title') or '', data.get('medium_display') or '', data.get('place_of_origin') or '')
                        }
                        self._translate_batch([item])
                        self._save_item_to_db(item)
                        return item

            elif item_id.startswith('cleveland_'):
                oid = item_id.split('_', 1)[1]
                url = f"https://openaccess-api.clevelandart.org/api/artworks/{oid}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json().get('data') or {}
                    image_url = data.get('images', {}).get('web', {}).get('url')
                    if image_url:
                        artist = data.get('creators', [{}])[0].get('description') if data.get('creators') else None
                        item = {
                            'id': item_id,
                            'title': data.get('title'),
                            'titleEn': data.get('title'),
                            'artist': artist or 'Bilinmiyor',
                            'date': data.get('creation_date') or 'Bilinmiyor',
                            'imageUrl': image_url,
                            'source': 'Cleveland Museum of Art',
                            'culture': data.get('culture', [None])[0],
                            'period': None,
                            'medium': data.get('technique'),
                            'dimensions': data.get('dimensions'),
                            'category': self._categorize_item(data.get('title') or '', data.get('technique') or '', data.get('culture', [None])[0] or '')
                        }
                        self._translate_batch([item])
                        self._save_item_to_db(item)
                        return item
        except Exception as e:
            logger.error(f"Error fetching item detail {item_id} from provider: {e}")

        return None

    def _save_item_to_db(self, item):
        try:
            existing = db.session.query(MuseumItem).filter(MuseumItem.id == item['id']).first()
            if not existing:
                new_item = MuseumItem(
                    id=item['id'],
                    title=item['title'],
                    title_en=item['titleEn'],
                    artist=item['artist'],
                    date=item['date'],
                    image_url=item['imageUrl'],
                    source=item['source'],
                    category=item['category'],
                    culture=item['culture'],
                    period=item['period'],
                    medium=item['medium'],
                    dimensions=item['dimensions'],
                    description=item.get('description'),
                    historical_context=item.get('historicalContext') or item.get('historical_context'),
                    fun_fact=item.get('funFact') or item.get('fun_fact'),
                    artist_bio=item.get('artistBio') or item.get('artist_bio'),
                )
                db.session.add(new_item)
            else:
                existing.title = item['title']
                existing.title_en = item['titleEn']
                existing.artist = item['artist']
                existing.date = item['date']
                existing.image_url = item['imageUrl']
                existing.category = item['category']
                existing.culture = item['culture']
                existing.period = item['period']
                existing.medium = item['medium']
                existing.dimensions = item['dimensions']
                
                # Update enriched fields if present
                if 'description' in item:
                    existing.description = item['description']
                if 'historicalContext' in item:
                    existing.historical_context = item['historicalContext']
                elif 'historical_context' in item:
                    existing.historical_context = item['historical_context']
                if 'funFact' in item:
                    existing.fun_fact = item['funFact']
                elif 'fun_fact' in item:
                    existing.fun_fact = item['fun_fact']
                if 'artistBio' in item:
                    existing.artist_bio = item['artistBio']
                elif 'artist_bio' in item:
                    existing.artist_bio = item['artist_bio']
                    
                existing.last_updated = datetime.utcnow()
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error saving item: {e}")

    def _categorize_item(self, title, description, culture):
        title_lower = str(title).lower() if title else ""
        desc_lower = str(description).lower() if description else ""
        culture_lower = str(culture).lower() if culture else ""
        
        text = f"{title_lower} {desc_lower} {culture_lower}"
        
        if any(term in text for term in ["ottoman", "osmanli", "sultan", "tughra", "constantinople", "iznik"]):
            return "ottoman"
        if any(term in text for term in ["calligraphy", "hat sanati", "script", "kuran", "quran", "manuscript", "folium", "vellum"]):
            return "calligraphy"
        if any(term in text for term in ["mosque", "mihrab", "minaret", "dome", "kuran", "quran", "islam", "muslim", "allah", "prophet", "kaaba", "mecca", "medina"]):
            return "islamic"
        if any(term in text for term in ["mosque", "church", "cathedral", "palace", "temple", "synagogue", "building", "architecture", "dome", "column"]):
            return "architecture"
        if any(term in text for term in ["ceramic", "tile", "pottery", "porcelain", "stoneware", "clay", "chini", "earthenware", "faience", "lusterware"]):
            return "ceramics"
        if any(term in text for term in ["carpet", "rug", "textile", "silk", "wool", "kilim", "embroidery", "velvet", "tapestry", "weaving"]):
            return "textiles"
        if any(term in text for term in ["painting", "canvas", "watercolor", "miniature", "oil on"]):
            return "painting"
        if any(term in text for term in ["sculpture", "statue", "bronze", "marble", "terracotta", "figurine"]):
            return "sculpture"
        if any(term in text for term in ["metalwork", "brass", "copper", "silver", "gold", "bronze", "iron", "steel", "sword", "armor", "ewer"]):
            return "metalwork"
            
        # Global categories
        if any(term in text for term in ["renaissance", "leonardo", "michelangelo", "raphael", "donatello", "botticelli", "titian"]):
            return "renaissance"
        if any(term in text for term in ["egypt", "pharaoh", "mummy", "mesopotamia", "babylon", "sumerian", "roman", "greek", "etruscan", "persian"]):
            return "ancient_civilizations"
        if any(term in text for term in ["modern", "impressionism", "picasso", "monet", "van gogh", "abstract", "cubism"]):
            return "modern_art"
        if any(term in text for term in ["china", "chinese", "japan", "japanese", "india", "indian", "buddha", "buddhism", "ming", "samurai"]):
            return "asian_art"
        if any(term in text for term in ["africa", "african", "tribal", "mask", "benin"]):
            return "african_art"
        if any(term in text for term in ["classical", "baroque", "rococo", "neoclassical", "romanticism"]):
            return "european_classical"
        if any(term in text for term in ["pre-columbian", "mayan", "aztec", "inca", "peru", "mexico"]):
            return "pre_columbian"
            
        return "islamic"



    def aggregate(self, query='Islamic Art', limit=20, page=1, culture=None, period=None, prefer_db=False, return_total=False):
        self._ensure_initialized()
        offset = (page - 1) * limit
        shallow_items = []
        
        def search_met():
            try:
                url = f"https://collectionapi.metmuseum.org/public/collection/v1/search?q={query}"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    object_ids = data.get('objectIDs') or []
                    return [{'id': f"met_{oid}", 'source': 'The Met'} for oid in object_ids]
            except Exception as e:
                logger.debug(f"Met search error: {e}")
            return []

        def search_rijks():
            try:
                key = os.getenv('RIJKSMUSEUM_API_KEY', 'fpNLbbas')
                url = f"https://www.rijksmuseum.nl/api/nl/collection?key={key}&q={query}&ps=50&imgonly=True"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    art_objects = data.get('artObjects') or []
                    results = []
                    for obj in art_objects:
                        image_url = obj.get('webImage', {}).get('url') if obj.get('webImage') else None
                        if not image_url:
                            continue
                        results.append({
                            'id': f"rijks_{obj.get('objectNumber')}",
                            'title': obj.get('title'),
                            'titleEn': obj.get('title'),
                            'artist': obj.get('principalOrFirstMaker'),
                            'imageUrl': image_url,
                            'source': 'Rijksmuseum',
                            'culture': culture or 'Dutch',
                            'period': period
                        })
                    return results
            except Exception as e:
                logger.debug(f"Rijks search error: {e}")
            return []

        def search_harvard():
            try:
                key = os.getenv('HARVARD_API_KEY', 'c6d88f60-d3ea-11e4-883a-d1668853f282')
                url = f"https://api.harvardartmuseums.org/object?apikey={key}&q={query}&size=50&hasimage=1"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    records = data.get('records') or []
                    results = []
                    for rec in records:
                        image_url = rec.get('primaryimageurl')
                        if not image_url:
                            continue
                        artist = rec.get('people', [{}])[0].get('name') if rec.get('people') else None
                        results.append({
                            'id': f"harvard_{rec.get('id')}",
                            'title': rec.get('title'),
                            'titleEn': rec.get('title'),
                            'artist': artist,
                            'imageUrl': image_url,
                            'source': 'Harvard Art Museums',
                            'culture': rec.get('culture') or culture,
                            'period': rec.get('period') or period
                        })
                    return results
            except Exception as e:
                logger.debug(f"Harvard search error: {e}")
            return []

        def search_artic():
            try:
                url = f"https://api.artic.edu/api/v1/artworks/search?q={query}&limit=50&fields=id,title,artist_title,image_id,date_display,place_of_origin"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    artworks = data.get('data') or []
                    results = []
                    for art in artworks:
                        image_id = art.get('image_id')
                        if not image_id:
                            continue
                        image_url = f"https://www.artic.edu/iiif/2/{image_id}/full/843,/0/default.jpg"
                        results.append({
                            'id': f"artic_{art.get('id')}",
                            'title': art.get('title'),
                            'titleEn': art.get('title'),
                            'artist': art.get('artist_title'),
                            'imageUrl': image_url,
                            'source': 'Art Institute of Chicago',
                            'culture': art.get('place_of_origin') or culture,
                            'period': art.get('date_display') or period
                        })
                    return results
            except Exception as e:
                logger.debug(f"ArtIC search error: {e}")
            return []

        def search_cleveland():
            try:
                url = f"https://openaccess-api.clevelandart.org/api/artworks/?q={query}&limit=50&has_image=1"
                resp = requests.get(url, timeout=10)
                if resp.status_code == 200:
                    data = resp.json()
                    artworks = data.get('data') or []
                    results = []
                    for art in artworks:
                        image_url = art.get('images', {}).get('web', {}).get('url')
                        if not image_url:
                            continue
                        artist = art.get('creators', [{}])[0].get('description') if art.get('creators') else None
                        results.append({
                            'id': f"cleveland_{art.get('id')}",
                            'title': art.get('title'),
                            'titleEn': art.get('title'),
                            'artist': artist,
                            'imageUrl': image_url,
                            'source': 'Cleveland Museum of Art',
                            'culture': art.get('culture', [None])[0] or culture,
                            'period': art.get('creation_date') or period
                        })
                    return results
            except Exception as e:
                logger.debug(f"Cleveland search error: {e}")
            return []

        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = [
                executor.submit(search_met),
                executor.submit(search_rijks),
                executor.submit(search_harvard),
                executor.submit(search_artic),
                executor.submit(search_cleveland)
            ]
            for f in futures:
                try:
                    shallow_items.extend(f.result())
                except Exception as e:
                    logger.error(f"Error in discovery future: {e}")
                    
        seen = set()
        unique_shallow = []
        for item in shallow_items:
            if item['id'] not in seen:
                seen.add(item['id'])
                unique_shallow.append(item)
                
        for item in unique_shallow:
            item['category'] = self._categorize_item(item.get('title') or query, '', item.get('culture'))
            
        paginated_shallow = unique_shallow[offset:offset+limit]
        
        final_items = []
        
        from flask import current_app
        app = current_app._get_current_object()
        
        def fetch_full_item(shallow):
            with app.app_context():
                item_id = shallow['id']
                
                try:
                    db_item = db.session.query(MuseumItem).filter(MuseumItem.id == item_id).first()
                    if db_item:
                        return db_item.to_dict()
                except Exception as e:
                    logger.error(f"Error querying DB for lazy fetch: {e}")
                    
                if item_id.startswith('met_'):
                    oid = item_id.split('_', 1)[1]
                    try:
                        url = f"https://collectionapi.metmuseum.org/public/collection/v1/objects/{oid}"
                        resp = requests.get(url, timeout=10)
                        if resp.status_code == 200:
                            data = resp.json()
                            image_url = data.get('primaryImageSmall') or data.get('primaryImage')
                            if not image_url:
                                return None
                            full_item = {
                                'id': item_id,
                                'title': data.get('title'),
                                'titleEn': data.get('title'),
                                'artist': data.get('artistDisplayName') or 'Bilinmiyor',
                                'date': data.get('objectDate') or 'Bilinmiyor',
                                'imageUrl': image_url,
                                'source': 'The Met',
                                'culture': data.get('culture') or culture,
                                'period': data.get('period') or period,
                                'medium': data.get('medium'),
                                'dimensions': data.get('dimensions'),
                                'category': self._categorize_item(data.get('title') or '', data.get('medium') or '', data.get('culture') or '')
                            }
                            return full_item
                    except Exception as e:
                        logger.error(f"Error fetching Met detail for {oid}: {e}")
                    return None
                else:
                    return {
                        'id': item_id,
                        'title': shallow.get('title') or 'İsimsiz Eser',
                        'titleEn': shallow.get('titleEn') or shallow.get('title'),
                        'artist': shallow.get('artist') or 'Bilinmiyor',
                        'date': shallow.get('date') or 'Bilinmiyor',
                        'imageUrl': shallow.get('imageUrl'),
                        'source': shallow.get('source'),
                        'culture': shallow.get('culture') or culture,
                        'period': shallow.get('period') or period,
                        'medium': shallow.get('medium'),
                        'dimensions': shallow.get('dimensions'),
                        'category': shallow.get('category')
                    }
        
        with ThreadPoolExecutor(max_workers=5) as executor:
            detail_results = list(executor.map(fetch_full_item, paginated_shallow))
            
        valid_details = [d for d in detail_results if d]
        
        self._translate_batch(valid_details)
        
        for item in valid_details:
            self._save_item_to_db(item)
                
        try:
            log_entry = MuseumDataFetchLog(query_str=query, fetched_count=len(valid_details))
            db.session.add(log_entry)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error saving log: {e}")
            
        if return_total:
            return valid_details, len(unique_shallow)
        return valid_details
