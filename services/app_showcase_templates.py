# -*- coding: utf-8 -*-
"""
FİKİR Mobil Uygulama Portal & Google Play Policy Vitrini HTML Şablonları
Ultra-Modern Glassmorphism Tasarım Sistemi (api.fikirogrencitoplulugu.org.tr ile birebir uyumlu)
"""

BASE_CSS = """
:root {
  --bg-primary: #070a13;
  --bg-secondary: #0b1120;
  --glass-bg: rgba(18, 26, 45, 0.72);
  --glass-card: rgba(22, 32, 54, 0.65);
  --glass-hover: rgba(28, 41, 70, 0.85);
  --glass-border: rgba(255, 255, 255, 0.08);
  --glass-border-hover: rgba(56, 189, 248, 0.35);
  --text-main: #f8fafc;
  --text-secondary: #cbd5e1;
  --text-muted: #94a3b8;
  --emerald: #10b981;
  --emerald-glow: rgba(16, 185, 129, 0.25);
  --cyan: #38bdf8;
  --cyan-glow: rgba(56, 189, 248, 0.25);
  --purple: #8b5cf6;
  --gold: #f59e0b;
  --radius-sm: 8px;
  --radius-md: 14px;
  --radius-lg: 20px;
  --radius-xl: 28px;
  --font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  --font-mono: 'JetBrains Mono', monospace;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  background-color: var(--bg-primary);
  background-image: 
    radial-gradient(ellipse at 15% 10%, rgba(16, 185, 129, 0.15) 0%, transparent 45%),
    radial-gradient(ellipse at 85% 15%, rgba(56, 189, 248, 0.12) 0%, transparent 45%),
    radial-gradient(ellipse at 50% 80%, rgba(139, 92, 246, 0.08) 0%, transparent 55%),
    radial-gradient(circle at 50% 50%, rgba(7, 10, 19, 0.5) 0%, var(--bg-primary) 100%);
  background-attachment: fixed;
  font-family: var(--font-sans);
  color: var(--text-main);
  line-height: 1.6;
  min-height: 100vh;
  overflow-x: hidden;
  -webkit-font-smoothing: antialiased;
}

/* Glassmorphism Classes */
.glass {
  background: var(--glass-card);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border: 1px solid var(--glass-border);
  box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(255, 255, 255, 0.03);
  transition: all 0.3s cubic-bezier(0.16, 1, 0.3, 1);
}

.glass:hover {
  border-color: var(--glass-border-hover);
  box-shadow: 0 16px 40px -10px rgba(16, 185, 129, 0.18), 0 0 20px rgba(56, 189, 248, 0.12);
}

.container {
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 24px;
}

/* Navbar */
.navbar-wrap {
  position: sticky;
  top: 16px;
  z-index: 1000;
  margin: 16px auto 32px;
  max-width: 1240px;
  padding: 0 24px;
}

.navbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 24px;
  border-radius: var(--radius-lg);
  background: rgba(14, 21, 37, 0.78);
  backdrop-filter: blur(24px);
  border: 1px solid var(--glass-border);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.37);
}

.nav-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  text-decoration: none;
  color: var(--text-main);
}

.nav-logo-icon {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(56, 189, 248, 0.2));
  border: 1px solid rgba(56, 189, 248, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  box-shadow: 0 0 15px var(--emerald-glow);
}

.nav-brand-title {
  font-size: 19px;
  font-weight: 700;
  letter-spacing: -0.4px;
  line-height: 1.2;
}

.nav-brand-sub {
  font-size: 11px;
  color: var(--text-muted);
  text-transform: uppercase;
  letter-spacing: 0.8px;
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 20px;
  list-style: none;
}

.nav-links a {
  text-decoration: none;
  color: var(--text-secondary);
  font-size: 14px;
  font-weight: 500;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  transition: all 0.2s ease;
}

.nav-links a:hover, .nav-links a.active {
  color: var(--cyan);
  background: rgba(56, 189, 248, 0.08);
}

.nav-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.btn-play {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: linear-gradient(135deg, #10b981 0%, #059669 100%);
  color: #fff;
  text-decoration: none;
  padding: 10px 18px;
  border-radius: var(--radius-md);
  font-weight: 600;
  font-size: 13.5px;
  box-shadow: 0 4px 18px var(--emerald-glow);
  transition: all 0.25s ease;
  border: 1px solid rgba(255, 255, 255, 0.15);
}

.btn-play:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 24px rgba(16, 185, 129, 0.4);
}

.btn-ghost {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  background: rgba(255, 255, 255, 0.05);
  color: var(--text-main);
  text-decoration: none;
  padding: 10px 16px;
  border-radius: var(--radius-md);
  font-weight: 500;
  font-size: 13px;
  border: 1px solid var(--glass-border);
  transition: all 0.2s ease;
}

.btn-ghost:hover {
  background: rgba(255, 255, 255, 0.1);
  border-color: rgba(255, 255, 255, 0.2);
}

/* Badge */
.pill-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  background: rgba(16, 185, 129, 0.12);
  border: 1px solid rgba(16, 185, 129, 0.3);
  color: #34d399;
}

.pulsing-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--emerald);
  box-shadow: 0 0 10px var(--emerald);
  animation: pulse-glow 2s infinite;
}

@keyframes pulse-glow {
  0% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.7); }
  70% { transform: scale(1.15); box-shadow: 0 0 0 8px rgba(16, 185, 129, 0); }
  100% { transform: scale(0.95); box-shadow: 0 0 0 0 rgba(16, 185, 129, 0); }
}

/* Gradient Headings */
.gradient-text {
  background: linear-gradient(135deg, #34d399 0%, #38bdf8 50%, #a78bfa 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

/* Policy Card Content Styles */
.policy-card {
  padding: 40px;
  border-radius: var(--radius-xl);
  margin-bottom: 40px;
}

.policy-header {
  border-bottom: 1px solid var(--glass-border);
  padding-bottom: 24px;
  margin-bottom: 32px;
}

.policy-header h1 {
  font-size: 32px;
  font-weight: 800;
  letter-spacing: -0.5px;
  margin-bottom: 10px;
}

.policy-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  font-size: 13px;
  color: var(--text-muted);
}

.policy-meta span {
  display: flex;
  align-items: center;
  gap: 6px;
}

.policy-body h2 {
  font-size: 20px;
  font-weight: 700;
  color: var(--cyan);
  margin: 32px 0 14px;
  padding-left: 12px;
  border-left: 3px solid var(--cyan);
}

.policy-body h3 {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-main);
  margin: 20px 0 10px;
}

.policy-body p {
  color: var(--text-secondary);
  font-size: 15px;
  line-height: 1.75;
  margin-bottom: 14px;
}

.policy-body ul {
  list-style: none;
  margin-bottom: 18px;
  padding-left: 6px;
}

.policy-body ul li {
  position: relative;
  padding-left: 24px;
  margin-bottom: 10px;
  color: var(--text-secondary);
  font-size: 14.5px;
  line-height: 1.6;
}

.policy-body ul li::before {
  content: "▹";
  position: absolute;
  left: 0;
  color: var(--emerald);
  font-weight: bold;
}

.alert-box {
  background: rgba(56, 189, 248, 0.08);
  border: 1px solid rgba(56, 189, 248, 0.25);
  border-radius: var(--radius-md);
  padding: 18px 22px;
  margin: 24px 0;
}

.alert-box.emerald {
  background: rgba(16, 185, 129, 0.08);
  border-color: rgba(16, 185, 129, 0.25);
}

.alert-box.gold {
  background: rgba(245, 158, 11, 0.08);
  border-color: rgba(245, 158, 11, 0.25);
}

.alert-box h4 {
  font-size: 15px;
  font-weight: 700;
  margin-bottom: 6px;
  color: var(--text-main);
}

.alert-box p {
  margin-bottom: 0;
  font-size: 13.5px;
}

/* Forms */
.form-group {
  margin-bottom: 20px;
}

.form-label {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  margin-bottom: 8px;
  color: var(--text-secondary);
}

.form-control {
  width: 100%;
  padding: 13px 16px;
  background: rgba(11, 17, 32, 0.7);
  border: 1px solid var(--glass-border);
  border-radius: var(--radius-md);
  color: var(--text-main);
  font-family: inherit;
  font-size: 14.5px;
  outline: none;
  transition: all 0.25s ease;
}

.form-control:focus {
  border-color: var(--cyan);
  box-shadow: 0 0 16px rgba(56, 189, 248, 0.2);
  background: rgba(14, 23, 44, 0.9);
}

textarea.form-control {
  resize: vertical;
  min-height: 110px;
}

.form-check {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  margin-top: 16px;
  cursor: pointer;
}

.form-check input {
  margin-top: 4px;
  width: 18px;
  height: 18px;
  accent-color: var(--emerald);
  cursor: pointer;
}

.form-check label {
  font-size: 13.5px;
  color: var(--text-secondary);
  line-height: 1.5;
  cursor: pointer;
}

/* Buttons */
.btn-submit {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  width: 100%;
  padding: 15px 24px;
  background: linear-gradient(135deg, #10b981 0%, #0284c7 100%);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-weight: 700;
  font-size: 15px;
  cursor: pointer;
  box-shadow: 0 4px 20px rgba(16, 185, 129, 0.3);
  transition: all 0.25s ease;
}

.btn-submit:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 30px rgba(56, 189, 248, 0.4);
}

.btn-danger {
  background: linear-gradient(135deg, #ef4444 0%, #b91c1c 100%);
  box-shadow: 0 4px 20px rgba(239, 68, 68, 0.3);
}

.btn-danger:hover {
  box-shadow: 0 8px 30px rgba(239, 68, 68, 0.45);
}

/* Footer */
footer {
  margin-top: 80px;
  padding: 40px 0 30px;
  border-top: 1px solid var(--glass-border);
  background: rgba(7, 10, 19, 0.85);
}

.footer-grid {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr 1fr;
  gap: 36px;
  margin-bottom: 40px;
}

.footer-brand p {
  color: var(--text-muted);
  font-size: 13.5px;
  margin-top: 12px;
  line-height: 1.6;
  max-width: 340px;
}

.footer-col h4 {
  font-size: 14.5px;
  font-weight: 700;
  margin-bottom: 18px;
  color: var(--text-main);
  text-transform: uppercase;
  letter-spacing: 0.8px;
}

.footer-col ul {
  list-style: none;
}

.footer-col ul li {
  margin-bottom: 10px;
}

.footer-col ul a {
  text-decoration: none;
  color: var(--text-muted);
  font-size: 13.5px;
  transition: color 0.2s ease;
}

.footer-col ul a:hover {
  color: var(--cyan);
}

.footer-bottom {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  padding-top: 24px;
  border-top: 1px solid rgba(255, 255, 255, 0.05);
  font-size: 12.5px;
  color: var(--text-muted);
}

/* Responsive */
@media (max-width: 900px) {
  .footer-grid {
    grid-template-columns: 1fr 1fr;
  }
  .nav-links {
    display: none;
  }
  .hero-grid {
    grid-template-columns: 1fr !important;
  }
}

@media (max-width: 640px) {
  .footer-grid {
    grid-template-columns: 1fr;
  }
  .policy-card {
    padding: 24px 18px;
  }
  .policy-header h1 {
    font-size: 24px;
  }
}
"""

def render_page(title: str, content_html: str, active_nav: str = 'home') -> str:
    """Tek tip, yüksek kaliteli Glassmorphism şablonu üretir"""
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title} — FİKİR Mobil Uygulama & Öğrenci Topluluğu</title>
  <meta name="description" content="Fırat Üniversitesi Fikir Öğrenci Topluluğu Resmi Mobil Uygulaması: 48 dilde Kuran-ı Kerim, Diyanet namaz vakitleri, kıble pusulası, dijital tespih, hatim halkası ve Play Store politika merkezi.">
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='85'>🌙</text></svg>">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
  <style>{BASE_CSS}</style>
</head>
<body>

  <!-- Top Navigation Bar -->
  <div class="navbar-wrap">
    <nav class="navbar">
      <a href="/" class="nav-brand">
        <div class="nav-logo-icon">🌙</div>
        <div>
          <div class="nav-brand-title">FİKİR <span style="color: var(--cyan); font-weight: 800;">Mobil</span></div>
          <div class="nav-brand-sub">Öğrenci Topluluğu</div>
        </div>
      </a>

      <ul class="nav-links">
        <li><a href="/" class="{'active' if active_nav == 'home' else ''}">Ana Sayfa</a></li>
        <li><a href="/privacy" class="{'active' if active_nav == 'privacy' else ''}">Gizlilik Politikası</a></li>
        <li><a href="/terms" class="{'active' if active_nav == 'terms' else ''}">Kullanım Koşulları</a></li>
        <li><a href="/prominent-disclosure" class="{'active' if active_nav == 'prominent' else ''}">İzin Aydınlatması</a></li>
        <li><a href="/delete-account" class="{'active' if active_nav == 'delete' else ''}">Hesap Silme</a></li>
        <li><a href="/support" class="{'active' if active_nav == 'support' else ''}">Destek</a></li>
      </ul>

      <div class="nav-actions">
        <a href="https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app" target="_blank" class="btn-play">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
            <path d="M3,20.5V3.5C3,2.91 3.34,2.39 3.84,2.15L13.69,12L3.84,21.85C3.34,21.6 3,21.09 3,20.5M16.81,15.12L6.05,21.34L14.54,12.85L16.81,15.12M20.16,10.81C20.5,11.08 20.75,11.5 20.75,12C20.75,12.5 20.53,12.9 20.18,13.18L17.89,14.5L15.39,12L17.89,9.5L20.16,10.81M6.05,2.66L16.81,8.88L14.54,11.15L6.05,2.66Z"/>
          </svg>
          Google Play'de Gör
        </a>
      </div>
    </nav>
  </div>

  <!-- Main Body Content -->
  <main class="container">
    {content_html}
  </main>

  <!-- Global Footer -->
  <footer>
    <div class="container">
      <div class="footer-grid">
        <div class="footer-brand">
          <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 12px;">
            <div class="nav-logo-icon" style="width: 36px; height: 36px; font-size: 18px;">🌙</div>
            <div style="font-size: 18px; font-weight: 800;">FİKİR Öğrenci Topluluğu</div>
          </div>
          <p>
            Fırat Üniversitesi kampüsünde başlayan kardeşlik, Kuran ve ilim seferberliğimizin dijital kapısı.
            48 dilde meal, Diyanet namaz vakitleri, kıble pusulası ve hatim halkalarıyla her an yanınızda.
          </p>
          <div style="margin-top: 16px; font-size: 12px; color: var(--emerald);">
            ● Paket: <code>org.fikirogrencitoplulugu.app</code> (v2.0 Google Play Ready)
          </div>
        </div>

        <div class="footer-col">
          <h4>Politika & Yasal</h4>
          <ul>
            <li><a href="/privacy">Gizlilik Politikası</a></li>
            <li><a href="/terms">Kullanım Koşulları</a></li>
            <li><a href="/prominent-disclosure">İzin & Açık Rıza</a></li>
            <li><a href="/delete-account">Hesap & Veri Silme</a></li>
            <li><a href="/app-ads.txt">app-ads.txt (AdMob)</a></li>
          </ul>
        </div>

        <div class="footer-col">
          <h4>Uygulama Alanları</h4>
          <ul>
            <li><a href="/#features">Kuran & Mealler</a></li>
            <li><a href="/#features">Diyanet Vakitleri</a></li>
            <li><a href="/#features">Kıble Pusulası</a></li>
            <li><a href="/#features">Dijital Zikirmatik</a></li>
            <li><a href="/#features">Hatim Halkaları</a></li>
          </ul>
        </div>

        <div class="footer-col">
          <h4>İletişim & Topluluk</h4>
          <ul>
            <li><a href="/support">Destek & Yardım</a></li>
            <li><a href="mailto:iletisim@fikirogrencitoplulugu.org.tr">E-Posta İletişim</a></li>
            <li><a href="https://api.fikirogrencitoplulugu.org.tr" target="_blank">Geliştirici API</a></li>
            <li><a href="https://fikirogrencitoplulugu.org.tr" target="_blank">Ana Web Sitesi</a></li>
          </ul>
        </div>
      </div>

      <div class="footer-bottom">
        <div>© 2026 Fırat Üniversitesi Fikir Öğrenci Topluluğu. Tüm hakları saklıdır.</div>
        <div>Tasarım: FİKİR Dark Glassmorphism Studio • Sunucu: Azure Cloud Production</div>
      </div>
    </div>
  </footer>

</body>
</html>
"""
