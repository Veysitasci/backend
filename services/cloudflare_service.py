# -*- coding: utf-8 -*-
"""
Cloudflare Service - Handles Cloudflare Turnstile verification
"""
import requests
import os
import logging

logger = logging.getLogger(__name__)

CLOUDFLARE_TURNSTILE_SECRET_KEY = os.getenv('CLOUDFLARE_TURNSTILE_SECRET_KEY', '1x0000000000000000000000000000000AA') # Default test key

def verify_turnstile_token(token, remote_ip=None):
    """
    Verifies a Cloudflare Turnstile token with Cloudflare's API.
    
    Args:
        token (str): The token received from the frontend Turnstile widget.
        remote_ip (str, optional): The client's IP address.
        
    Returns:
        dict: The response from Cloudflare API.
    """
    if not token:
        return {"success": False, "error-codes": ["missing-input-response"]}
    
    try:
        data = {
            'secret': CLOUDFLARE_TURNSTILE_SECRET_KEY,
            'response': token,
        }
        if remote_ip:
            data['remoteip'] = remote_ip
            
        response = requests.post(
            'https://challenges.cloudflare.com/turnstile/v0/siteverify',
            data=data,
            timeout=10
        )
        
        result = response.json()
        
        if result.get('success'):
            logger.info(f"✅ Cloudflare Turnstile verification successful")
        else:
            logger.warning(f"❌ Cloudflare Turnstile verification failed: {result.get('error-codes')}")
            
        return result
        
    except Exception as e:
        logger.error(f"❌ Cloudflare Turnstile verification error: {str(e)}")
        return {"success": False, "error-codes": ["internal-error"], "message": str(e)}
