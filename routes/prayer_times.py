# -*- coding: utf-8 -*-
import logging
from flask import Blueprint, jsonify, request
from backend.services.diyanet_scraper import get_or_fetch_city_prayer_times
from backend.utils.decorators import token_required

logger = logging.getLogger(__name__)

# Register this in app.py or public.py
# Let's create a new blueprint just for prayer times to keep it clean
prayer_times_bp = Blueprint('prayer_times', __name__)

@prayer_times_bp.route('/vakitler/turkey', methods=['GET'])
def get_turkey_prayer_times():
    """
    Returns today's prayer times for a given city in Turkey.
    Example: GET /api/vakitler/turkey?city=istanbul
    """
    city = request.args.get('city', '').strip()
    
    if not city:
        return jsonify({'success': False, 'error': 'City parameter is required'}), 400

    # Normalize Turkish characters
    from backend.services.diyanet_scraper import _normalize
    city_normalized = _normalize(city)
    
    # Try fetching or scraping
    try:
        data = get_or_fetch_city_prayer_times(city_normalized)
        
        if not data:
            return jsonify({
                'success': False, 
                'error': f'Could not find or fetch prayer times for {city}. Ensure the city is spelled correctly and is a province in Turkey.'
            }), 404
            
        return jsonify({
            'success': True,
            'data': data
        }), 200
        
    except Exception as e:
        logger.error(f"Error serving prayer times for {city}: {e}")
        return jsonify({'success': False, 'error': 'Internal Server Error fetching prayer times'}), 500

@prayer_times_bp.route('/vakitler/aladhan', methods=['GET'])
def get_aladhan_prayer_times():
    """
    Returns prayer times using Aladhan API with specified calculation method.
    Supports both daily and monthly data.
    Examples: 
    - Daily: GET /api/vakitler/aladhan?lat=38.6748&lon=39.2226&method=13
    - Monthly: GET /api/vakitler/aladhan?lat=38.6748&lon=39.2226&method=13&month=12&year=2024
    """
    try:
        lat = request.args.get('lat', type=float)
        lon = request.args.get('lon', type=float)
        method = request.args.get('method', 13, type=int)  # Default: Diyanet (13)
        month = request.args.get('month', type=int)
        year = request.args.get('year', type=int)
        
        if not lat or not lon:
            return jsonify({'success': False, 'error': 'Latitude and longitude parameters are required'}), 400
            
        # Import here to avoid circular imports
        import requests
        from datetime import datetime
        
        today = datetime.now()
        
        # If month/year not provided, use current month/year
        if not month:
            month = today.month
        if not year:
            year = today.year
            
        # Call Aladhan API for monthly data
        aladhan_url = f"https://api.aladhan.com/v1/calendar?latitude={lat}&longitude={lon}&method={method}&month={month}&year={year}"
        response = requests.get(aladhan_url, timeout=15)
        
        if not response.ok:
            return jsonify({'success': False, 'error': f'Aladhan API error: {response.status_code}'}), 500
            
        api_data = response.json()
        
        if not api_data.get('data'):
            return jsonify({'success': False, 'error': 'Invalid API response'}), 500
        
        # Check if requesting monthly data
        if request.args.get('month') or request.args.get('year'):
            # Return full monthly data
            monthly_data = []
            for day_data in api_data['data']:
                timings = day_data.get('timings', {})
                monthly_data.append({
                    'date': day_data.get('date', {}).get('gregorian', {}).get('date', ''),
                    'times': {
                        'imsak': timings.get('Fajr', '').split(' ')[0],
                        'gunes': timings.get('Sunrise', '').split(' ')[0],
                        'ogle': timings.get('Dhuhr', '').split(' ')[0],
                        'ikindi': timings.get('Asr', '').split(' ')[0],
                        'aksam': timings.get('Maghrib', '').split(' ')[0],
                        'yatsi': timings.get('Isha', '').split(' ')[0]
                    }
                })
            
            return jsonify({
                'success': True,
                'data': monthly_data
            }), 200
        else:
            # Return today's data only
            day = today.day
            if len(api_data['data']) < day:
                return jsonify({'success': False, 'error': 'Invalid API response'}), 500
                
            today_data = api_data['data'][day - 1]
            timings = today_data.get('timings', {})
            
            # Format response similar to Diyanet API
            from backend.services.geocoding_service import GeocodingService
            geo = GeocodingService.reverse_geocode(lat, lon)
            city_name = geo.get('city') or f"Lat: {lat}, Lon: {lon}"
            country_name = geo.get('country') or 'Global'

            formatted_data = {
                'city': city_name,
                'country': country_name,
                'country_code': geo.get('country_code', ''),
                'flag': geo.get('flag', ''),
                'date': today.strftime('%Y-%m-%d'),
                'method': method,
                'times': {
                    'imsak': timings.get('Fajr', '').split(' ')[0],
                    'gunes': timings.get('Sunrise', '').split(' ')[0],
                    'ogle': timings.get('Dhuhr', '').split(' ')[0],
                    'ikindi': timings.get('Asr', '').split(' ')[0],
                    'aksam': timings.get('Maghrib', '').split(' ')[0],
                    'yatsi': timings.get('Isha', '').split(' ')[0]
                }
            }
            
            return jsonify({
                'success': True,
                'data': formatted_data
            }), 200
        
    except Exception as e:
        logger.error(f"Error serving Aladhan prayer times: {e}")
        return jsonify({'success': False, 'error': 'Internal Server Error'}), 500
