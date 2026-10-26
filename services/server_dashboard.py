# -*- coding: utf-8 -*-
"""
FİKİR Quran API Documentation
Sade, modern ve hızlı Kuran-ı Kerim REST API Endpoint Rehberi.
Sunucu donanım/log bilgilerini gizler, geliştiriciler için temiz endpoint dökümantasyonu sunar.
"""
import os
import logging
from flask import render_template_string, jsonify, request

logger = logging.getLogger(__name__)

QURAN_API_DOC_HTML = """<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>FİKİR Quran API Documentation</title>
  <link rel="icon" type="image/png" href="https://fikirogrencitoplulugu.org.tr/favicon.ico">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #090e17;
      --card-bg: #111827;
      --card-border: #1f2937;
      --text-main: #f3f4f6;
      --text-muted: #9ca3af;
      --primary: #10b981;
      --primary-light: #34d399;
      --primary-dim: rgba(16, 185, 129, 0.12);
      --badge-get: #059669;
      --badge-bg: rgba(16, 185, 129, 0.15);
      --code-bg: #030712;
    }
    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }
    body {
      background-color: var(--bg);
      color: var(--text-main);
      font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
      line-height: 1.6;
      padding: 40px 20px;
    }
    .container {
      max-width: 980px;
      margin: 0 auto;
    }
    header {
      margin-bottom: 36px;
      padding-bottom: 24px;
      border-bottom: 1px solid var(--card-border);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .brand-row {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 16px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .brand-icon {
      width: 44px;
      height: 44px;
      border-radius: 12px;
      background: var(--primary-dim);
      border: 1px solid var(--primary);
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 22px;
    }
    .brand-title h1 {
      font-size: 24px;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: #ffffff;
    }
    .brand-title p {
      font-size: 13px;
      color: var(--text-muted);
    }
    .status-badge {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 6px 14px;
      border-radius: 9999px;
      background: var(--primary-dim);
      border: 1px solid rgba(16, 185, 129, 0.3);
      color: var(--primary-light);
      font-size: 12px;
      font-weight: 600;
    }
    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background-color: var(--primary);
      box-shadow: 0 0 10px var(--primary);
    }
    .base-url-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 14px 18px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      margin-top: 10px;
    }
    .base-url-label {
      font-size: 13px;
      color: var(--text-muted);
      font-weight: 500;
    }
    .base-url-code {
      font-family: 'JetBrains Mono', monospace;
      color: var(--primary-light);
      background: var(--code-bg);
      padding: 6px 12px;
      border-radius: 8px;
      font-size: 13px;
      border: 1px solid #1f2937;
    }
    .category-title {
      font-size: 16px;
      font-weight: 700;
      color: #ffffff;
      margin: 32px 0 16px 0;
      display: flex;
      align-items: center;
      gap: 10px;
      letter-spacing: -0.01em;
    }
    .category-title::before {
      content: '';
      width: 4px;
      height: 18px;
      background: var(--primary);
      border-radius: 2px;
    }
    .endpoint-list {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .endpoint-card {
      background: var(--card-bg);
      border: 1px solid var(--card-border);
      border-radius: 12px;
      padding: 18px 20px;
      transition: all 0.2s ease;
    }
    .endpoint-card:hover {
      border-color: rgba(16, 185, 129, 0.4);
      box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25);
    }
    .endpoint-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      flex-wrap: wrap;
      margin-bottom: 8px;
    }
    .endpoint-route {
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    .method-tag {
      background: var(--badge-bg);
      color: var(--primary-light);
      border: 1px solid rgba(16, 185, 129, 0.3);
      padding: 3px 9px;
      border-radius: 6px;
      font-family: 'JetBrains Mono', monospace;
      font-size: 11px;
      font-weight: 700;
    }
    .endpoint-path {
      font-family: 'JetBrains Mono', monospace;
      font-size: 14px;
      color: #ffffff;
      font-weight: 500;
    }
    .test-link {
      font-size: 12px;
      color: var(--primary-light);
      text-decoration: none;
      padding: 4px 10px;
      border-radius: 6px;
      background: rgba(255, 255, 255, 0.04);
      border: 1px solid var(--card-border);
      transition: all 0.15s ease;
    }
    .test-link:hover {
      background: var(--primary-dim);
      border-color: var(--primary);
    }
    .endpoint-desc {
      font-size: 13.5px;
      color: var(--text-muted);
      margin-bottom: 6px;
    }
    .endpoint-sample {
      font-family: 'JetBrains Mono', monospace;
      font-size: 12px;
      color: #6b7280;
    }
    footer {
      margin-top: 60px;
      padding-top: 24px;
      border-top: 1px solid var(--card-border);
      text-align: center;
      font-size: 12px;
      color: #6b7280;
    }
    footer a {
      color: var(--primary-light);
      text-decoration: none;
    }
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand-row">
        <div class="brand">
          <div class="brand-icon">📖</div>
          <div class="brand-title">
            <h1>FİKİR Quran API</h1>
            <p>Kuran-ı Kerim Veri, Meal, Tefsir ve Ses Servisleri</p>
          </div>
        </div>
        <div class="status-badge">
          <span class="status-dot"></span>
          <span>Sistem Aktif (v1.5.0)</span>
        </div>
      </div>

      <div class="base-url-card">
        <span class="base-url-label">Temel İstek Adresi (Base URL):</span>
        <span class="base-url-code">https://api.fikirogrencitoplulugu.org.tr/api/quran</span>
      </div>
    </header>

    <main>
      <!-- SURELER -->
      <div class="category-title">Sure İşlemleri</div>
      <div class="endpoint-list">
        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/surahs</span>
            </div>
            <a class="test-link" href="/api/quran/surahs" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">1'den 114'e kadar tüm surelerin listesi, isimleri, ayet sayıları ve nüzul sırası.</div>
          <div class="endpoint-sample">Örnek: /api/quran/surahs</div>
        </div>

        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/surah/{surah_number}</span>
            </div>
            <a class="test-link" href="/api/quran/surah/1" target="_blank">Test Et (Fatiha) ↗</a>
          </div>
          <div class="endpoint-desc">Belirtilen surenin tüm ayetleri, Arapça metni, Türkçe meali ve sure detayları.</div>
          <div class="endpoint-sample">Örnek: /api/quran/surah/1 (Fatiha), /api/quran/surah/36 (Yasin)</div>
        </div>
      </div>

      <!-- AYETLER & KELİMELER -->
      <div class="category-title">Ayet & Tefsir Detayları</div>
      <div class="endpoint-list">
        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/ayah/{surah}/{ayah}</span>
            </div>
            <a class="test-link" href="/api/quran/ayah/1/1" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Tek bir ayetin Arapça orijinal metni, okunuşu ve Türkçe meali.</div>
          <div class="endpoint-sample">Örnek: /api/quran/ayah/2/255 (Ayetel Kürsi)</div>
        </div>

        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/tafsir/{surah}/{ayah}</span>
            </div>
            <a class="test-link" href="/api/quran/tafsir/1/1" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Ayetin güvenilir kaynaklardan detaylı açıklaması ve tefsir metni.</div>
          <div class="endpoint-sample">Örnek: /api/quran/tafsir/1/1</div>
        </div>

        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/word-by-word/{surah}/{ayah}</span>
            </div>
            <a class="test-link" href="/api/quran/word-by-word/1/1" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Kelime kelime Kuran incelemesi; her kelimenin Arapça yazılışı, okunuşu ve birebir Türkçe karşılığı.</div>
          <div class="endpoint-sample">Örnek: /api/quran/word-by-word/1/1</div>
        </div>
      </div>

      <!-- SES & SENKRONİZASYON -->
      <div class="category-title">Ses & Zamanlama (Audio Timings)</div>
      <div class="endpoint-list">
        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/audio/timings/{surah}</span>
            </div>
            <a class="test-link" href="/api/quran/audio/timings/1" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Ses çalar için suredeki ayetlerin milisaniye cinsinden başlama ve bitiş zaman damgaları.</div>
          <div class="endpoint-sample">Örnek: /api/quran/audio/timings/1</div>
        </div>

        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/reciters/surah/{reciter_key}/{surah}</span>
            </div>
            <a class="test-link" href="/api/quran/reciters/surah/ar.alafasy/1" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Farklı hafızların (Mişari Raşid vb.) sure kıraat ses dosyaları bağlantıları.</div>
          <div class="endpoint-sample">Örnek: /api/quran/reciters/surah/ar.alafasy/1</div>
        </div>
      </div>

      <!-- ARAMA & MEALLER -->
      <div class="category-title">Arama & Çeviriler</div>
      <div class="endpoint-list">
        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/search?q={arama_terimi}</span>
            </div>
            <a class="test-link" href="/api/quran/search?q=namaz" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Kuran-ı Kerim ayetleri ve mealleri içerisinde kelime veya konu araması yapar.</div>
          <div class="endpoint-sample">Örnek: /api/quran/search?q=sabır&page=1</div>
        </div>

        <div class="endpoint-card">
          <div class="endpoint-header">
            <div class="endpoint-route">
              <span class="method-tag">GET</span>
              <span class="endpoint-path">/api/quran/translations</span>
            </div>
            <a class="test-link" href="/api/quran/translations" target="_blank">Test Et ↗</a>
          </div>
          <div class="endpoint-desc">Sistemde yüklü olan Türkçe ve yabancı dil meal paketlerinin listesi.</div>
          <div class="endpoint-sample">Örnek: /api/quran/translations</div>
        </div>
      </div>
    </main>

    <footer>
      <p>FİKİR Öğrenci Topluluğu • İslam Rehberim Backend API</p>
    </footer>
  </div>
</body>
</html>
"""

def render_server_dashboard(app):
    """Sade ve modern Quran API Dokümantasyon sayfasını sunar."""
    if request.args.get('format') == 'json' or 'application/json' in request.headers.get('Accept', ''):
        return jsonify({
            'status': 'online',
            'service': 'FİKİR Quran API',
            'version': '1.5.0',
            'base_url': 'https://api.fikirogrencitoplulugu.org.tr/api/quran',
            'endpoints': [
                '/api/quran/surahs',
                '/api/quran/surah/<int:surah_number>',
                '/api/quran/ayah/<int:surah>/<int:ayah>',
                '/api/quran/tafsir/<int:surah>/<int:ayah>',
                '/api/quran/word-by-word/<int:surah>/<int:ayah>',
                '/api/quran/audio/timings/<int:surah>',
                '/api/quran/reciters/surah/<reciter>/<int:surah>',
                '/api/quran/search?q=<query>',
                '/api/quran/translations'
            ]
        })
    return render_template_string(QURAN_API_DOC_HTML)

def get_server_logs_json():
    """Gereksiz log çıktısını boşaltır."""
    return jsonify([])
