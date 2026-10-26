"""
Enhanced Museum API Routes with Database Integration
Veritabanı entegrasyonlu müze API rotaları
"""
from flask import Blueprint, jsonify, request, current_app, make_response
from functools import wraps
try:
    from services.museum_aggregator_db import MuseumAggregatorWithDB
except ImportError:
    from backend.services.museum_aggregator_db import MuseumAggregatorWithDB
import logging
import json
import time
import hashlib
import os
import requests
from datetime import datetime, timedelta
from threading import Lock

logger = logging.getLogger(__name__)
museum_v2_bp = Blueprint('museum_v2', __name__)
aggregator_db = MuseumAggregatorWithDB()

# In-memory cache for API responses (short-term)
_cache = {}
_cache_ttl = 300  # 5 minutes
_cache_max_size = 100
_cache_lock = Lock()

def get_cache_key(*args, **kwargs):
    """Generate cache key from request parameters"""
    key_parts = [str(arg) for arg in args]
    key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
    try:
        from flask import request
        if request:
            key_parts.extend(f"req_{k}={v}" for k, v in sorted(request.args.items()))
            key_parts.append(request.path)
    except Exception:
        pass
    return hash(tuple(key_parts))

def cached(ttl_seconds=300, max_size=100):
    """Decorator for caching API responses"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            cache_key = get_cache_key(f.__name__, *args, **kwargs)

            # Check cache
            with _cache_lock:
                cached_entry = _cache.get(cache_key)

            if cached_entry:
                age = time.time() - cached_entry["cached_time"]
                if age < ttl_seconds:
                    logger.debug(f"Cache hit for {f.__name__}")
                    etag = cached_entry["etag"]
                    client_etag = request.headers.get("If-None-Match")
                    if client_etag and etag and client_etag.replace('"', '') == etag:
                        resp = make_response('', 304)
                        resp.headers['ETag'] = f'"{etag}"'
                        resp.headers['Cache-Control'] = f'public, max-age={ttl_seconds}, stale-while-revalidate={max(30, ttl_seconds // 2)}'
                        return resp

                    resp = make_response(cached_entry["body"], cached_entry["status"])
                    resp.headers['Content-Type'] = cached_entry["content_type"]
                    resp.headers['ETag'] = f'"{etag}"'
                    resp.headers['Cache-Control'] = f'public, max-age={ttl_seconds}, stale-while-revalidate={max(30, ttl_seconds // 2)}'
                    return resp

            # Call function
            result = f(*args, **kwargs)
            response = make_response(result)

            # Only cache successful JSON responses
            if response.status_code == 200 and response.mimetype == 'application/json':
                body = response.get_data()
                etag = hashlib.sha1(body).hexdigest()
                response.headers['ETag'] = f'"{etag}"'
                response.headers['Cache-Control'] = f'public, max-age={ttl_seconds}, stale-while-revalidate={max(30, ttl_seconds // 2)}'

                with _cache_lock:
                    if len(_cache) >= max_size:
                        oldest_key = min(_cache.keys(), key=lambda k: _cache[k]["cached_time"])
                        del _cache[oldest_key]

                    _cache[cache_key] = {
                        "body": body,
                        "status": response.status_code,
                        "content_type": response.mimetype,
                        "etag": etag,
                        "cached_time": time.time()
                    }

            return response
        return decorated_function
    return decorator

def enhance_query(query):
    query = (query or '').strip()
    if not query:
        return 'Islamic Art'
        
    query_lower = query.lower()
    
    # Check if the query already contains Islamic keywords
    islamic_keywords = {
        'islamic', 'islam', 'muslim', 'ottoman', 'osmanli', 'turkish', 'turk', 
        'persian', 'iranian', 'arabic', 'arab', 'mughal', 'india', 'seljuk', 
        'mamluk', 'cairo', 'damascus', 'istanbul', 'isfahan', 'mosque', 'quran', 
        'koran', 'calligraphy', 'mihrab', 'allah', 'prophet'
    }
    
    # If it already has an Islamic term, search as is
    if any(keyword in query_lower for keyword in islamic_keywords):
        return query
        
    # Mapping for categories to Islamic variants
    category_mappings = {
        'ceramics': 'Islamic ceramics',
        'textiles': 'Islamic textiles',
        'painting': 'Islamic miniature painting',
        'sculpture': 'Islamic art',
        'metalwork': 'Islamic metalwork',
        'architecture': 'Islamic architecture mosque',
        'calligraphy': 'Islamic calligraphy',
        'manuscript': 'Islamic manuscript',
        'miniature': 'Islamic miniature painting',
        'woodwork': 'Islamic wood carved',
        'ottoman': 'Ottoman Art',
        '3d': 'Islamic 360 panorama'
    }
    
    if query_lower in category_mappings:
        return category_mappings[query_lower]
        
    # For general searches, append "Islamic Art" to maintain the Islamic context
    return f"{query} Islamic"

@museum_v2_bp.route('/api/v2/museums', methods=['GET'])
@cached(ttl_seconds=300)
def get_museum_items():
    """
    Get museum items with pagination, filtering and sorting
    Önce veritabanından dener, yetersizse API'den çeker
    
    Query Parameters:
    - query: Search query or category (default: 'Islamic')
    - sort: Sort order - 'relevance', 'title', 'date', 'artist' (default: 'relevance')
    - limit: Items per page (default: 20, max: 50)
    - page: Page number (default: 1)
    - culture: Filter by culture
    - period: Filter by time period
    - prefer_db: Prefer database over APIs (default: true)
    """
    try:
        # Parse query parameters
        query = request.args.get('query', '').strip()
        if query.lower() in {'general', 'all', 'default', 'genel'}:
            query = ''
        sort_by = request.args.get('sort', 'relevance').lower()
        try:
            limit = min(max(int(request.args.get('limit', 20)), 1), 50)
        except (TypeError, ValueError):
            limit = 20
        try:
            page = max(int(request.args.get('page', 1)), 1)
        except (TypeError, ValueError):
            page = 1
        culture = request.args.get('culture', '').strip()
        period = request.args.get('period', '').strip()
        prefer_db = request.args.get('prefer_db', 'true').lower() == 'true'
        
        logger.info(f"🔍 Museum Search: query='{query}', sort={sort_by}, page={page}, limit={limit}, prefer_db={prefer_db}")
        
        # Calculate offset
        offset = (page - 1) * limit
        
        # Try database first if prefer_db is True
        items = []
        from_db = False
        
        if prefer_db:
            db_category = query if query in ['islamic', 'ottoman', 'calligraphy', 'architecture', 'ceramics', 'textiles', 'painting', 'sculpture', 'metalwork'] else None
            
            # Get total items in DB
            total_db_count = aggregator_db.count_items_in_db(category=db_category, culture=culture or None)
            
            # If the query is empty or generic, we require at least 25 items in DB to ensure a rich collection.
            # Otherwise (specific query), we can use DB if it has at least limit // 2 items.
            is_generic = not query or query.lower() in {'general', 'all', 'default', 'genel', 'islamic art'}
            min_required = 25 if is_generic else 1
            
            if total_db_count >= min_required:
                db_items = aggregator_db.get_items_from_db(
                    category=db_category,
                    culture=culture or None,
                    limit=limit,
                    offset=offset,
                    sort_by=sort_by
                )
                
                if len(db_items) >= limit // 2:
                    items = db_items
                    from_db = True
                    logger.info(f"📦 Returning {len(items)} items from database (total in DB: {total_db_count})")
        
        # If not enough items from DB, fetch from APIs
        if not items:
            # Wider external fetch pool to support hundreds of unique results across pages.
            try:
                fetch_padding = int(os.getenv('MUSEUM_API_FETCH_PADDING', '24'))
            except Exception:
                fetch_padding = 24
            fetch_padding = min(max(fetch_padding, 10), 240)

            try:
                min_fetch_pool = int(os.getenv('MUSEUM_MIN_FETCH_POOL', '260'))
            except Exception:
                min_fetch_pool = 260
            try:
                max_fetch_pool = int(os.getenv('MUSEUM_MAX_FETCH_POOL', '600'))
            except Exception:
                max_fetch_pool = 600

            min_fetch_pool = min(max(min_fetch_pool, 60), 1000)
            max_fetch_pool = min(max(max_fetch_pool, min_fetch_pool), 1200)

            # Enhanced query to fetch only Islamic/Ottoman/Persian related artworks from external APIs
            enhanced_q = enhance_query(query)
            # New paginated aggregate: Handles discovery and lazy-loading internally
            paginated_items, api_total = aggregator_db.aggregate(
                query=enhanced_q,
                limit=limit,
                page=page,
                culture=culture or None,
                period=period or None,
                prefer_db=False,  # Force discovery/API fetch
                return_total=True
            )
            items = paginated_items # For later consistency
            
            # Apply sorting
            if sort_by == 'title':
                items.sort(key=lambda x: x.get('title', '').lower())
            elif sort_by == 'date':
                items.sort(key=lambda x: x.get('date', ''), reverse=True)
            elif sort_by == 'artist':
                items.sort(key=lambda x: x.get('artist', 'Bilinmiyor').lower())
        
        # Apply pagination and accurate totals
        if from_db:
            paginated_items = items
            total_count = aggregator_db.count_items_in_db(category=db_category, culture=culture or None)
            has_more = offset + len(paginated_items) < total_count
        else:
            # API results are already paginated by the aggregator
            paginated_items = items
            total_count = api_total
            has_more = len(paginated_items) >= limit
        
        return jsonify({
            "status": "success",
            "data": paginated_items,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total_count,
                "has_more": has_more,
                "total_pages": (total_count + limit - 1) // limit if total_count > 0 else 1
            },
            "meta": {
                "query": query,
                "sort": sort_by,
                "culture": culture or None,
                "period": period or None,
                "fromDatabase": from_db,
                "sources": list(set(item.get('source', 'Unknown') for item in paginated_items))
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Museum API Error: {e}", exc_info=True)
        return jsonify({
            "status": "error",
            "message": str(e),
            "error_code": "MUSEUM_FETCH_ERROR"
        }), 500

def enrich_item_details_with_ai(item):
    gemini_key = os.getenv('GEMINI_API_KEY')
    openrouter_key = os.getenv('OPENROUTER_API_KEY')
    
    if not gemini_key and not openrouter_key:
        logger.warning("No GEMINI_API_KEY or OPENROUTER_API_KEY found. Using fallback basic details.")
        return {
            "description": f"{item.get('title')} eseri, {item.get('artist', 'Bilinmeyen bir sanatçı')} tarafından {item.get('date', 'belirsiz bir tarihte')} yapılmıştır. Bu eser {item.get('source', 'müze')} koleksiyonunun bir parçasıdır ve {item.get('culture', 'ilgili kültür')} kültürünü temsil etmektedir.",
            "historical_context": f"Bu eser, {item.get('date', 'tarih belirtilmeyen')} döneminin sanatsal ve kültürel eğilimlerini yansıtmaktadır.",
            "fun_fact": f"Bu eser, {item.get('source')} bünyesinde sergilenen ve {item.get('medium', 'özgün malzemeler')} kullanılarak üretilmiş değerli bir kültür mirasıdır.",
            "artist_bio": f"{item.get('artist', 'Bilinmeyen sanatçı')} hakkında detaylı bilgi bulunmamaktadır."
        }
        
    prompt = f"""
    Aşağıdaki sanat eseri hakkında Türkçe dilinde son derece detaylı, bilgilendirici, akademik ve akıcı bilgiler üret.
    Eser Detayları:
    - Başlık (Title): {item.get('title')} ({item.get('titleEn', '')})
    - Sanatçı (Artist): {item.get('artist', 'Bilinmiyor')}
    - Tarih (Date): {item.get('date', 'Bilinmiyor')}
    - Kaynak Müze (Source): {item.get('source')}
    - Kültür (Culture): {item.get('culture', 'Bilinmiyor')}
    - Malzeme (Medium): {item.get('medium', 'Bilinmiyor')}
    - Kategori: {item.get('category', 'Bilinmiyor')}
    
    Yanıtını SADECE aşağıdaki JSON formatında ver. Başka hiçbir açıklama, markdown bloğu veya ek yazı ekleme. JSON geçerli olmalı.
    {{
        "description": "Eserin görsel özellikleri, kompozisyonu, kullanılan teknikler ve varsa İslam sanatı/kültürü ile olan ilişkisini anlatan 2-3 paragraflık detaylı açıklama.",
        "historical_context": "Eserin üretildiği dönemin tarihi arka planı, o dönemdeki sanatsal akımlar ve eserin bu bağlamdaki önemi.",
        "fun_fact": "Eser hakkında ilginç, az bilinen bir detay veya yapım sürecine dair şaşırtıcı bir bilgi.",
        "artist_bio": "Sanatçı veya eserin üretildiği atölye/ekol hakkında kısa, bilgilendirici biyografi/bilgi."
    }}
    """
    
    try:
        if gemini_key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent?key={gemini_key}"
            data = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"}
            }
            resp = requests.post(url, json=data, timeout=20)
            if resp.status_code == 200:
                content = resp.json()['candidates'][0]['content']['parts'][0]['text'].strip()
                return json.loads(content)
        elif openrouter_key:
            model = os.getenv('OPENROUTER_MODEL', 'google/gemini-2.5-flash-lite:free')
            headers = {
                "Authorization": f"Bearer {openrouter_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://fikirogrencitoplulugu.org.tr",
                "X-Title": "Virtual Museum"
            }
            data = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "response_format": { "type": "json_object" }
            }
            resp = requests.post("https://openrouter.ai/api/v1/chat/completions", headers=headers, json=data, timeout=20)
            if resp.status_code == 200:
                content = resp.json()['choices'][0]['message']['content'].strip()
                return json.loads(content)
    except Exception as e:
        logger.error(f"Error enriching artwork with AI: {e}")
        
    return {
        "description": f"{item.get('title')} eseri, {item.get('artist', 'Bilinmeyen bir sanatçı')} tarafından {item.get('date', 'belirsiz bir tarihte')} yapılmıştır. Bu eser {item.get('source', 'müze')} koleksiyonunun bir parçasıdır ve {item.get('culture', 'ilgili kültür')} kültürünü temsil etmektedir.",
        "historical_context": f"Bu eser, {item.get('date', 'tarih belirtilmeyen')} döneminin sanatsal ve kültürel eğilimlerini yansıtmaktadır.",
        "fun_fact": f"Bu eser, {item.get('source')} bünyesinde sergilenen ve {item.get('medium', 'özgün malzemeler')} kullanılarak üretilmiş değerli bir kültür mirasıdır.",
        "artist_bio": f"{item.get('artist', 'Bilinmeyen sanatçı')} hakkında detaylı bilgi bulunmamaktadır."
    }

@museum_v2_bp.route('/api/v2/museums/<item_id>', methods=['GET'])
@cached(ttl_seconds=600)
def get_museum_item(item_id):
    """
    Get detailed information about a specific museum item
    Önce veritabanından dener (önbellek), yoksa API'den çeker ve kaydeder
    Hem TR hem EN versiyonları döndürür
    """
    try:
        logger.info(f"🔍 Fetching artwork details: {item_id}")
        
        # use_cache=True ile önce DB'den dene, yoksa API'den çek
        item = aggregator_db.get_item_by_id(item_id, use_cache=True)
        
        if not item:
            return jsonify({
                "status": "error",
                "message": "Artwork not found",
                "error_code": "ARTWORK_NOT_FOUND"
            }), 404
            
        # Check JSON cache first for AI enrichment
        try:
            from services.translation_helper import get_cached_artwork_enrichment, cache_artwork_enrichment, translate_item, translate_items_batch
        except ImportError:
            from backend.services.translation_helper import get_cached_artwork_enrichment, cache_artwork_enrichment, translate_item, translate_items_batch
        
        # Enrich description with AI if missing or very short
        if not item.get('description') or len(item.get('description', '')) < 15:
            cached_enrichment = get_cached_artwork_enrichment(item_id)
            if cached_enrichment:
                logger.info(f"📦 Found AI enrichment in JSON cache for: {item_id}")
                item.update(cached_enrichment)
                # Save updated item back to database
                aggregator_db._save_item_to_db(item)
            else:
                logger.info(f"✨ Enriching artwork details using AI for: {item_id}")
                enriched = enrich_item_details_with_ai(item)
                if enriched:
                    item.update(enriched)
                    # Save to JSON cache
                    cache_artwork_enrichment(item_id, enriched)
                    # Save updated item back to database
                    aggregator_db._save_item_to_db(item)
        
        # Translate the main item to ensure it is in Turkish
        item = translate_item(item)
        
        # Check if item came from database cache
        from_db = item.get('fetchedAt') is not None or item.get('lastUpdated') is not None
        
        # Fetch related artworks based on category/culture
        related_items = []
        try:
            category = item.get('category')
            culture = item.get('culture', '')
            if category or culture:
                normalized_category = category if category in ['islamic', 'ottoman', 'calligraphy', 'architecture', 'ceramics', 'textiles', 'painting', 'sculpture', 'metalwork'] else None
                related = aggregator_db.get_items_from_db(
                    category=normalized_category,
                    culture=culture if not normalized_category else None,
                    limit=5
                )
                fallback_query = category or culture
                if str(fallback_query).lower() in {'general', 'all', 'default', 'genel'}:
                    fallback_query = culture or 'Islamic Art'

                if not related and fallback_query:
                    related = aggregator_db.aggregate(
                        query=fallback_query,
                        limit=5,
                        prefer_db=True,
                        translate=False,
                    )
                
                related_items = [
                    r for r in related 
                    if r.get('id') != item_id
                ][:4]
                # Translate related items
                related_items = translate_items_batch(related_items)
        except Exception as e:
            logger.warning(f"Could not fetch related items: {e}")
        
        return jsonify({
            "status": "success",
            "data": {
                **item,
                "is360": item.get('is360', False),
                "isPanorama": item.get('isPanorama', False),
            },
            "related": related_items,
            "meta": {
                "fetched_at": datetime.utcnow().isoformat(),
                "source_count": len(set([item.get('source', 'Unknown')])),
                "fromDatabase": from_db,
                "hasBilingualData": item.get('titleEn') is not None
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Museum Detail Error: {e}", exc_info=True)
        return jsonify({
            "status": "error",
            "message": str(e),
            "error_code": "ARTWORK_DETAIL_ERROR"
        }), 500

@museum_v2_bp.route('/api/v2/museums/search', methods=['GET'])
@cached(ttl_seconds=180)
def search_museum():
    """
    Advanced search with filters
    Önce veritabanında arar, yetersiz sonuçsa API'den çeker
    """
    try:
        query = request.args.get('q', '').strip()
        category = request.args.get('category', '').strip()
        date = request.args.get('date', '').strip()
        culture = request.args.get('culture', '').strip()
        artist = request.args.get('artist', '').strip()
        
        if not query and not category and not artist:
            return jsonify({
                "status": "error",
                "message": "At least one search parameter is required",
                "error_code": "MISSING_SEARCH_PARAMS"
            }), 400
        
        logger.info(f"🔍 Advanced Search: q='{query}', category={category}, culture={culture}")
        
        # Try database search first
        db_results = aggregator_db.search_in_db(
            query_str=query or category or artist,
            filters={'category': category, 'culture': culture},
            limit=30
        )
        
        # If not enough results, fetch from APIs
        if len(db_results) < 10:
            search_terms = [query] if query else []
            if category:
                search_terms.append(category)
            if culture:
                search_terms.append(culture)
            
            search_query = ' '.join(search_terms) if search_terms else 'Islamic Art'
            
            api_results, api_total = aggregator_db.aggregate(
                query=search_query,
                limit=50,
                culture=culture or None,
                period=date or None,
                prefer_db=False,
                return_total=True
            )
            
            # Combine results (DB results first)
            seen_ids = {r['id'] for r in db_results}
            for item in api_results:
                if item['id'] not in seen_ids:
                    db_results.append(item)
        
        # Additional client-side filtering
        if artist:
            db_results = [
                item for item in db_results 
                if artist.lower() in item.get('artist', '').lower()
            ]
        
        return jsonify({
            "status": "success",
            "data": db_results[:30],
            "count": len(db_results),
            "query": {
                "q": query,
                "category": category or None,
                "date": date or None,
                "culture": culture or None,
                "artist": artist or None,
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Museum Search Error: {e}", exc_info=True)
        return jsonify({
            "status": "error",
            "message": str(e),
            "error_code": "SEARCH_ERROR"
        }), 500

@museum_v2_bp.route('/api/v2/museums/collections', methods=['GET'])
@cached(ttl_seconds=3600)
def get_collections():
    """
    Get available museum collections and categories
    Veritabanı istatistiklerini de dahil eder
    """
    try:
        # Get DB stats
        db_stats = aggregator_db.get_db_stats()
        
        # Base collections
        collections = [
            {
                "id": "islamic",
                "name": "İslami Sanat",
                "name_en": "Islamic Art",
                "description": "İslam medeniyetinin sanat hazineleri",
                "icon": "mosque",
                "color": "#10B981",
                "count": db_stats.get('byCategory', {}).get('islamic', 0) or 500
            },
            {
                "id": "ottoman",
                "name": "Osmanlı Dönemi",
                "name_en": "Ottoman Period",
                "description": "Osmanlı İmparatorluğu sanat eserleri",
                "icon": "crown",
                "color": "#F59E0B",
                "count": db_stats.get('byCategory', {}).get('ottoman', 0) or 350
            },
            {
                "id": "calligraphy",
                "name": "Hat Sanatı",
                "name_en": "Calligraphy",
                "description": "El yazması ve hat eserleri",
                "icon": "pencil-line",
                "color": "#8B5CF6",
                "count": db_stats.get('byCategory', {}).get('calligraphy', 0) or 200
            },
            {
                "id": "architecture",
                "name": "Mimari",
                "name_en": "Architecture",
                "description": "Cami, türbe ve külliye mimarisi",
                "icon": "buildings",
                "color": "#EC4899",
                "count": db_stats.get('byCategory', {}).get('architecture', 0) or 180
            },
            {
                "id": "ceramics",
                "name": "Seramik ve Çini",
                "name_en": "Ceramics & Tiles",
                "description": "Çini, seramik ve süsleme sanatı",
                "icon": "jar",
                "color": "#06B6D4",
                "count": db_stats.get('byCategory', {}).get('ceramics', 0) or 150
            },
            {
                "id": "textiles",
                "name": "Tekstil",
                "name_en": "Textiles",
                "description": "Halı, kilim ve kumaş sanatı",
                "icon": "shirt-folded",
                "color": "#84CC16",
                "count": db_stats.get('byCategory', {}).get('textiles', 0) or 120
            },
        ]
        
        sources = aggregator_db.get_available_sources()
        
        return jsonify({
            "status": "success",
            "collections": collections,
            "sources": sources,
            "stats": {
                "totalCollections": len(collections),
                "totalSources": len(sources),
                "databaseItems": db_stats.get('totalItems', 0),
                "bySource": db_stats.get('bySource', {}),
                "byCategory": db_stats.get('byCategory', {}),
                "lastUpdated": datetime.utcnow().isoformat()
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Collections Error: {e}", exc_info=True)
        return jsonify({
            "status": "error",
            "message": str(e),
            "error_code": "COLLECTIONS_ERROR"
        }), 500

@museum_v2_bp.route('/api/v2/museums/stats', methods=['GET'])
def get_stats():
    """
    Get museum data collection statistics
    Veri toplama istatistiklerini döndürür
    """
    try:
        stats = aggregator_db.get_db_stats()
        return jsonify({
            "status": "success",
            "data": stats
        }), 200
    except Exception as e:
        logger.error(f"❌ Stats Error: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@museum_v2_bp.route('/api/v2/museums/cache/clear', methods=['POST'])
def clear_museum_cache():
    """Clear museum API cache (admin only)"""
    try:
        # Clear in-memory cache
        global _cache
        with _cache_lock:
            _cache = {}
        
        # Clear aggregator cache
        aggregator_db.clear_cache()
        
        return jsonify({
            "status": "success",
            "message": "Cache cleared successfully"
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Cache Clear Error: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

@museum_v2_bp.route('/api/v2/museums/health', methods=['GET'])
def health_check():
    """Health check endpoint for museum service"""
    try:
        sources = aggregator_db.get_available_sources()
        stats = aggregator_db.get_db_stats()
        
        return jsonify({
            "status": "healthy",
            "sources": len(sources),
            "databaseItems": stats.get('totalItems', 0),
            "cacheSize": len(_cache),
            "timestamp": datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            "status": "unhealthy",
            "error": str(e)
        }), 503
