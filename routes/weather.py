# -*- coding: utf-8 -*-
"""
Weather Proxy Route - Keeps OpenWeatherMap API key server-side (Release Checklist #3)
and enables 15-minute Edge/CDN caching for mobile clients.
"""
import os
import logging
import requests
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)
weather_bp = Blueprint("weather", __name__)

OPENWEATHER_BASE = "https://api.openweathermap.org/data/2.5"
OPENWEATHER_GEO = "https://api.openweathermap.org/geo/1.0"


def _get_api_key() -> str:
    return (os.getenv("OPENWEATHER_API_KEY") or "").strip()


@weather_bp.route("/api/weather", methods=["GET"])
def proxy_weather():
    """Proxy OpenWeatherMap current weather or forecast with server-side API key."""
    api_key = _get_api_key()
    if not api_key:
        return jsonify({"error": "Weather proxy not configured"}), 503

    mode = (request.args.get("mode") or "weather").strip().lower()
    if mode not in ("weather", "forecast"):
        return jsonify({"error": "Invalid mode"}), 400

    lat = request.args.get("lat")
    lon = request.args.get("lon")
    q = request.args.get("q")
    lang = request.args.get("lang", "tr")
    units = request.args.get("units", "metric")

    params = {"appid": api_key, "lang": lang, "units": units}
    if lat and lon:
        params["lat"] = lat
        params["lon"] = lon
    elif q:
        params["q"] = q
    else:
        return jsonify({"error": "lat/lon or q required"}), 400

    try:
        resp = requests.get(f"{OPENWEATHER_BASE}/{mode}", params=params, timeout=8)
        return (resp.content, resp.status_code, {"Content-Type": "application/json"})
    except Exception as e:
        logger.warning(f"[WeatherProxy] Upstream error: {e}")
        return jsonify({"error": "Weather upstream unavailable"}), 502


@weather_bp.route("/api/weather/geo", methods=["GET"])
def proxy_weather_geo():
    """Proxy OpenWeatherMap geocoding search."""
    api_key = _get_api_key()
    if not api_key:
        return jsonify({"error": "Weather proxy not configured"}), 503

    q = (request.args.get("q") or "").strip()
    limit = request.args.get("limit", "5")
    if not q:
        return jsonify({"error": "q required"}), 400

    try:
        resp = requests.get(
            f"{OPENWEATHER_GEO}/direct",
            params={"q": q, "limit": limit, "appid": api_key},
            timeout=8,
        )
        return (resp.content, resp.status_code, {"Content-Type": "application/json"})
    except Exception as e:
        logger.warning(f"[WeatherProxy] Geo upstream error: {e}")
        return jsonify({"error": "Weather geo unavailable"}), 502
