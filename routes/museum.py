from flask import Blueprint, jsonify, request, current_app
from functools import wraps
from backend.services.aggregator import MuseumAggregatorEnhanced
import logging
import json
import time
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)
museum_bp = Blueprint('museum', __name__)
aggregator = MuseumAggregatorEnhanced()

# In-memory cache with TTL
_cache = {}
_cache_ttl = 300  # 5 minutes
_cache_max_size = 100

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
            if cache_key in _cache:
                cached_data, cached_time = _cache[cache_key]
                if time.time() - cached_time < ttl_seconds:
                    logger.debug(f"Cache hit for {f.__name__}")
                    return cached_data
            
            # Call function
            result = f(*args, **kwargs)
            
            # Cache result
            if len(_cache) >= max_size:
                # Remove oldest entry
                oldest_key = min(_cache.keys(), key=lambda k: _cache[k][1])
                del _cache[oldest_key]
            
            _cache[cache_key] = (result, time.time())
            return result
        return decorated_function
    return decorator

def clear_cache():
    """Clear all cached data"""
    global _cache
    _cache = {}
    logger.info("Museum cache cleared")

@museum_bp.route('/api/v2/museums', methods=['GET'])
@cached(ttl_seconds=300)
def get_museum_items():
    """
    Get museum items with pagination, filtering and sorting
    
    Query Parameters:
    - query: Search query or category (default: 'Islamic')
    - sort: Sort order - 'relevance', 'title', 'date', 'artist' (default: 'relevance')
    - limit: Items per page (default: 20, max: 50)
    - page: Page number (default: 1)
    - culture: Filter by culture
    - period: Filter by time period
    """
    try:
        # Parse query parameters
        query = request.args.get('query', '').strip()
        sort_by = request.args.get('sort', 'relevance').lower()
        limit = min(int(request.args.get('limit', 20)), 50)
        page = max(int(request.args.get('page', 1)), 1)
        culture = request.args.get('culture', '').strip()
        period = request.args.get('period', '').strip()
        
        logger.info(f"🔍 Museum Search: query='{query}', sort={sort_by}, page={page}, limit={limit}")
        
        # Calculate offset
        offset = (page - 1) * limit
        
        # Determine how many items we need the aggregator to fetch
        fetch_limit = offset + limit + 10
        
        # Get items from aggregator
        items = aggregator.aggregate(
            query=query or 'Islamic Art',
            limit=fetch_limit,
            culture=culture or None,
            period=period or None
        )
        
        # Apply sorting
        if sort_by == 'title':
            items.sort(key=lambda x: x.get('title', '').lower())
        elif sort_by == 'date':
            items.sort(key=lambda x: x.get('date', ''), reverse=True)
        elif sort_by == 'artist':
            items.sort(key=lambda x: x.get('artist', 'Bilinmiyor').lower())
        
        # Apply pagination
        total_count = len(items)
        paginated_items = items[offset:offset + limit]
        has_more = offset + limit < total_count
        
        return jsonify({
            "status": "success",
            "data": paginated_items,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total_count,
                "has_more": has_more,
                "total_pages": (total_count + limit - 1) // limit
            },
            "meta": {
                "query": query,
                "sort": sort_by,
                "culture": culture or None,
                "period": period or None,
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

@museum_bp.route('/api/v2/museums/<item_id>', methods=['GET'])
@cached(ttl_seconds=600)  # Cache individual items longer
def get_museum_item(item_id):
    """
    Get detailed information about a specific museum item
    
    Includes:
    - Full artwork details
    - Related artworks
    - 360 panorama support detection
    """
    try:
        logger.info(f"🔍 Fetching artwork details: {item_id}")
        
        item = aggregator.get_item_by_id(item_id)
        
        if not item:
            return jsonify({
                "status": "error",
                "message": "Artwork not found",
                "error_code": "ARTWORK_NOT_FOUND"
            }), 404
        
        # Fetch related artworks based on category/culture
        related_items = []
        try:
            category = item.get('category') or item.get('culture', '')
            if category:
                related = aggregator.aggregate(query=category, limit=5)
                related_items = [
                    r for r in related 
                    if r.get('id') != item_id
                ][:4]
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
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Museum Detail Error: {e}", exc_info=True)
        return jsonify({
            "status": "error",
            "message": str(e),
            "error_code": "ARTWORK_DETAIL_ERROR"
        }), 500

@museum_bp.route('/api/v2/museums/search', methods=['GET'])
@cached(ttl_seconds=180)
def search_museum():
    """
    Advanced search with filters
    
    Query Parameters:
    - q: Search query
    - category: Filter by category
    - date: Filter by date/period
    - culture: Filter by culture
    - artist: Filter by artist name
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
        
        # Build search query
        search_terms = [query] if query else []
        if category:
            search_terms.append(category)
        if culture:
            search_terms.append(culture)
        
        search_query = ' '.join(search_terms) if search_terms else 'Islamic Art'
        
        # Get filtered results
        items = aggregator.aggregate(
            query=search_query,
            limit=50,
            culture=culture or None,
            period=date or None
        )
        
        # Additional client-side filtering
        if artist:
            items = [
                item for item in items 
                if artist.lower() in item.get('artist', '').lower()
            ]
        
        return jsonify({
            "status": "success",
            "data": items[:30],  # Limit results
            "count": len(items),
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

@museum_bp.route('/api/v2/museums/collections', methods=['GET'])
@cached(ttl_seconds=3600)  # Cache for 1 hour
def get_collections():
    """
    Get available museum collections and categories
    
    Returns curated collections and category statistics
    """
    try:
        collections = [
            {
                "id": "islamic",
                "name": "İslami Sanat",
                "name_en": "Islamic Art",
                "description": "İslam medeniyetinin sanat hazineleri",
                "icon": "mosque",
                "color": "#10B981",
                "count": 500
            },
            {
                "id": "ottoman",
                "name": "Osmanlı Dönemi",
                "name_en": "Ottoman Period",
                "description": "Osmanlı İmparatorluğu sanat eserleri",
                "icon": "crown",
                "color": "#F59E0B",
                "count": 350
            },
            {
                "id": "calligraphy",
                "name": "Hat Sanatı",
                "name_en": "Calligraphy",
                "description": "El yazması ve hat eserleri",
                "icon": "pencil-line",
                "color": "#8B5CF6",
                "count": 200
            },
            {
                "id": "architecture",
                "name": "Mimari",
                "name_en": "Architecture",
                "description": "Cami, türbe ve külliye mimarisi",
                "icon": "buildings",
                "color": "#EC4899",
                "count": 180
            },
            {
                "id": "ceramics",
                "name": "Seramik ve Çini",
                "name_en": "Ceramics & Tiles",
                "description": "Çini, seramik ve süsleme sanatı",
                "icon": "jar",
                "color": "#06B6D4",
                "count": 150
            },
            {
                "id": "textiles",
                "name": "Tekstil",
                "name_en": "Textiles",
                "description": "Halı, kilim ve kumaş sanatı",
                "icon": "shirt-folded",
                "color": "#84CC16",
                "count": 120
            },
        ]
        
        sources = aggregator.get_available_sources()
        
        return jsonify({
            "status": "success",
            "collections": collections,
            "sources": sources,
            "stats": {
                "total_collections": len(collections),
                "total_sources": len(sources),
                "last_updated": datetime.utcnow().isoformat()
            }
        }), 200
        
    except Exception as e:
        logger.error(f"❌ Collections Error: {e}", exc_info=True)
        return jsonify({
            "status": "error",
            "message": str(e),
            "error_code": "COLLECTIONS_ERROR"
        }), 500

@museum_bp.route('/api/v2/museums/cache/clear', methods=['POST'])
def clear_museum_cache():
    """Clear museum API cache (admin only)"""
    try:
        clear_cache()
        aggregator.clear_cache()
        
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

@museum_bp.route('/api/v2/museums/health', methods=['GET'])
def health_check():
    """Health check endpoint for museum service"""
    try:
        sources = aggregator.get_available_sources()
        
        return jsonify({
            "status": "healthy",
            "sources": len(sources),
            "cache_size": len(_cache),
            "timestamp": datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({
            "status": "unhealthy",
            "error": str(e)
        }), 503
