# -*- coding: utf-8 -*-
import logging
from flask import Blueprint, jsonify, request
from backend.utils.hijri_calc import HijriConverter
from datetime import datetime

logger = logging.getLogger(__name__)

islamic_calendar_bp = Blueprint('islamic_calendar', __name__)

@islamic_calendar_bp.route('/calendar/hijri-to-gregorian', methods=['GET'])
def hijri_to_gregorian():
    """
    Convert Hijri date to Gregorian.
    Example: GET /api/calendar/hijri-to-gregorian?year=1445&month=9&day=1
    """
    try:
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        day = request.args.get('day', type=int)
        
        if not all([year, month, day]):
            return jsonify({'success': False, 'error': 'Year, month, and day are required'}), 400
            
        gy, gm, gd = HijriConverter.convert_hijri_to_gregorian(year, month, day)
        
        return jsonify({
            'success': True,
            'data': {
                'gregorian': {
                    'year': gy,
                    'month': gm,
                    'day': gd,
                    'iso': f"{gy}-{gm:02d}-{gd:02d}"
                },
                'hijri': {
                    'year': year,
                    'month': month,
                    'day': day
                }
            }
        }), 200
    except Exception as e:
        logger.error(f"Error converting Hijri to Gregorian: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@islamic_calendar_bp.route('/calendar/gregorian-to-hijri', methods=['GET'])
def gregorian_to_hijri():
    """
    Convert Gregorian date to Hijri.
    Example: GET /api/calendar/gregorian-to-hijri?year=2024&month=3&day=11
    """
    try:
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        day = request.args.get('day', type=int)
        
        # If not provided, use today
        if not all([year, month, day]):
            today = datetime.now()
            year, month, day = today.year, today.month, today.day
            
        hy, hm, hd = HijriConverter.convert_gregorian_to_hijri(year, month, day)
        
        return jsonify({
            'success': True,
            'data': {
                'gregorian': {
                    'year': year,
                    'month': month,
                    'day': day,
                    'iso': f"{year}-{month:02d}-{day:02d}"
                },
                'hijri': {
                    'year': hy,
                    'month': hm,
                    'day': hd
                }
            }
        }), 200
    except Exception as e:
        logger.error(f"Error converting Gregorian to Hijri: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@islamic_calendar_bp.route('/calendar/month', methods=['GET'])
def get_month_calendar():
    """
    Returns Hijri dates for each day in a Gregorian month.
    Example: GET /api/calendar/month?year=2024&month=3
    """
    try:
        year = request.args.get('year', type=int)
        month = request.args.get('month', type=int)
        
        if not year or not month:
            today = datetime.now()
            year, month = today.year, today.month
            
        import calendar
        _, num_days = calendar.monthrange(year, month)
        
        days = []
        for d in range(1, num_days + 1):
            hy, hm, hd = HijriConverter.convert_gregorian_to_hijri(year, month, d)
            days.append({
                'day': d,
                'hijri': {
                    'year': hy,
                    'month': hm,
                    'day': hd
                }
            })
            
        return jsonify({
            'success': True,
            'data': {
                'year': year,
                'month': month,
                'days': days
            }
        }), 200
    except Exception as e:
        logger.error(f"Error fetching month calendar: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@islamic_calendar_bp.route('/calendar/special-days', methods=['GET'])
def get_special_days():
    """
    Returns significant Islamic days for a given Hijri year.
    """
    try:
        h_year = request.args.get('year', type=int)
        if not h_year:
            # Current hijri year
            today = datetime.now()
            h_year, _, _ = HijriConverter.convert_gregorian_to_hijri(today.year, today.month, today.day)
            
        special_days = [
            {'name': 'Islamic New Year', 'month': 1, 'day': 1},
            {'name': 'Ashura', 'month': 1, 'day': 10},
            {'name': 'Mawlid al-Nabi', 'month': 3, 'day': 12},
            {'name': 'Regaib Kandili', 'month': 7, 'day': 1}, # Approx, usually first Thursday of Rajab
            {'name': 'Miraj Kandili', 'month': 7, 'day': 27},
            {'name': 'Berat Kandili', 'month': 8, 'day': 15},
            {'name': 'Ramadan Start', 'month': 9, 'day': 1},
            {'name': 'Laylat al-Qadr', 'month': 9, 'day': 27},
            {'name': 'Eid al-Fitr Day 1', 'month': 10, 'day': 1},
            {'name': 'Eid al-Fitr Day 2', 'month': 10, 'day': 2},
            {'name': 'Eid al-Fitr Day 3', 'month': 10, 'day': 3},
            {'name': 'Day of Arafah', 'month': 12, 'day': 9},
            {'name': 'Eid al-Adha Day 1', 'month': 12, 'day': 10},
            {'name': 'Eid al-Adha Day 2', 'month': 12, 'day': 11},
            {'name': 'Eid al-Adha Day 3', 'month': 12, 'day': 12},
            {'name': 'Eid al-Adha Day 4', 'month': 12, 'day': 13},
        ]
        
        result = []
        for sd in special_days:
            gy, gm, gd = HijriConverter.convert_hijri_to_gregorian(h_year, sd['month'], sd['day'])
            result.append({
                'name': sd['name'],
                'hijri': {
                    'year': h_year,
                    'month': sd['month'],
                    'day': sd['day']
                },
                'gregorian': {
                    'year': gy,
                    'month': gm,
                    'day': gd,
                    'iso': f"{gy}-{gm:02d}-{gd:02d}"
                }
            })
            
        return jsonify({
            'success': True,
            'data': result
        }), 200
    except Exception as e:
        logger.error(f"Error fetching special days: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
