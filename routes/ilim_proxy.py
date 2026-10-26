# -*- coding: utf-8 -*-
"""
İlim Arşivi Backend Proxy
Bu dosya, FİKİR ana backend'ine gelen `/ilim/api/*` isteklerini alıp
Port 3000'de çalışan İlim Arşivi backend'ine iletir. (Application-level Proxy)
"""
from flask import Blueprint, request, Response, jsonify
import requests
import logging

logger = logging.getLogger(__name__)

ilim_proxy_bp = Blueprint('ilim_proxy', __name__)

@ilim_proxy_bp.route('/ilim/api', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
@ilim_proxy_bp.route('/ilim/api/<path:path>', methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'])
def proxy_to_ilim(path=""):
    """
    Gelen istekleri Port 3000'e (İlim Arşivi backend'ine) yönlendirir.
    """
    query_string = request.query_string.decode('utf-8')
    target_url = f"http://127.0.0.1:3000/ilim/api/{path}" if path else "http://127.0.0.1:3000/ilim/api"
    if query_string:
        target_url = f"{target_url}?{query_string}"
    
    logger.info(f"🔄 Proxying request to İlim Arşivi: {target_url}")
    
    if request.method == 'OPTIONS':
        return Response("", status=200)
        
    try:
        # Gelen header'ları kopyala (Host hariç)
        headers = {key: value for (key, value) in request.headers if key.lower() != 'host'}
        
        # İstek gönder
        resp = requests.request(
            method=request.method,
            url=target_url,
            headers=headers,
            data=request.get_data(),
            cookies=request.cookies,
            allow_redirects=False,
            timeout=30
        )
        
        # Dönüş header'larını kopyala
        excluded_headers = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
        response_headers = [(name, value) for (name, value) in resp.raw.headers.items()
                            if name.lower() not in excluded_headers and not name.lower().startswith('access-control-')]
        
        response = Response(resp.content, resp.status_code, response_headers)
        return response
        
    except requests.exceptions.ConnectionError:
        logger.error(f"❌ İlim Arşivi proxy hatası: Bağlantı reddedildi (Port 3000 çalışıyor mu?)")
        return jsonify({
            "status": "error", 
            "message": "İlim Arşivi servisine ulaşılamıyor (Bağlantı Hatası)",
            "proxy_target": target_url
        }), 503
    except Exception as e:
        logger.error(f"❌ İlim Arşivi proxy genel hatası: {str(e)}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({
            "status": "error", 
            "message": "İlim Arşivi servisine yönlendirme başarısız oldu",
            "details": str(e)
        }), 500
