# -*- coding: utf-8 -*-
"""
FİKİR Mobil Uygulama Sayfa İçerikleri (Google Play Uyumlu)
"""

def get_home_content() -> str:
    return """
    <!-- Hero Section -->
    <section style="padding: 40px 0 60px;">
      <div style="display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 40px; align-items: center;" class="hero-grid">
        <div>
          <div class="pill-badge" style="margin-bottom: 20px;">
            <div class="pulsing-dot"></div>
            <span>Google Play Store Yayında • v2.0 Resmi Sürüm</span>
          </div>

          <h1 style="font-size: clamp(32px, 5vw, 48px); font-weight: 800; line-height: 1.15; margin-bottom: 20px; letter-spacing: -1px;">
            Gönülleri Buluşturan, <br/>
            <span class="gradient-text">İlmi ve Kuran'ı</span> Yaşatan Mobil Dünya
          </h1>

          <p style="font-size: 16px; color: var(--text-secondary); line-height: 1.7; margin-bottom: 30px; max-width: 560px;">
            Fırat Üniversitesi Fikir Öğrenci Topluluğu'nun resmi mobil uygulamasıyla 48 dilde Kuran-ı Kerim,
            Diyanet uyumlu namaz vakitleri, hassas kıble pusulası, dijital zikirmatik, hatim halkaları ve kardeşlik etkinlikleri cebinizde.
            <strong>Tamamen ücretsiz, kullanıcı kontrollü şeffaf reklam modları ve gizlilik öncelikli.</strong>
          </p>

          <div style="display: flex; flex-wrap: wrap; gap: 14px; margin-bottom: 36px;">
            <a href="https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app" target="_blank" class="btn-play" style="padding: 14px 24px; font-size: 15px;">
              <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor">
                <path d="M3,20.5V3.5C3,2.91 3.34,2.39 3.84,2.15L13.69,12L3.84,21.85C3.34,21.6 3,21.09 3,20.5M16.81,15.12L6.05,21.34L14.54,12.85L16.81,15.12M20.16,10.81C20.5,11.08 20.75,11.5 20.75,12C20.75,12.5 20.53,12.9 20.18,13.18L17.89,14.5L15.39,12L17.89,9.5L20.16,10.81M6.05,2.66L16.81,8.88L14.54,11.15L6.05,2.66Z"/>
              </svg>
              Google Play'den İndir
            </a>

            <a href="/download" class="btn-ghost" style="padding: 14px 22px; font-size: 14.5px;">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
                <polyline points="7 10 12 15 17 10"></polyline>
                <line x1="12" y1="15" x2="12" y2="3"></line>
              </svg>
              Doğrudan APK İndir
            </a>

            <a href="https://quran.fikirogrencitoplulugu.org.tr" target="_blank" class="btn-ghost" style="padding: 14px 20px; font-size: 14px; color: var(--cyan);">
              Web Portalı →
            </a>
          </div>

          <!-- Mini Badges -->
          <div style="display: flex; flex-wrap: wrap; gap: 20px; font-size: 13px; color: var(--text-muted);">
            <div style="display: flex; align-items: center; gap: 6px;">
              <span style="color: var(--emerald);">✓</span> 48+ Dil Desteği
            </div>
            <div style="display: flex; align-items: center; gap: 6px;">
              <span style="color: var(--emerald);">✓</span> Şeffaf Reklam Modları
            </div>
            <div style="display: flex; align-items: center; gap: 6px;">
              <span style="color: var(--emerald);">✓</span> Diyanet Senkronize
            </div>
            <div style="display: flex; align-items: center; gap: 6px;">
              <span style="color: var(--emerald);">✓</span> Açık & Güvenli
            </div>
          </div>
        </div>

        <!-- Simulated Mobile Mockup -->
        <div style="display: flex; justify-content: center; position: relative;">
          <div style="position: absolute; width: 340px; height: 340px; background: radial-gradient(circle, rgba(16, 185, 129, 0.25) 0%, transparent 70%); filter: blur(40px); z-index: 0;"></div>
          
          <div class="glass" style="position: relative; z-index: 1; width: 320px; border-radius: 44px; padding: 14px; border: 3px solid rgba(255, 255, 255, 0.12); box-shadow: 0 25px 60px -15px rgba(0, 0, 0, 0.8), 0 0 35px rgba(56, 189, 248, 0.15); background: #0c1222;">
            <!-- Notch / Dynamic Island -->
            <div style="width: 100px; height: 20px; background: #000; border-radius: 12px; margin: 0 auto 12px; display: flex; align-items: center; justify-content: center; gap: 6px;">
              <div style="width: 7px; height: 7px; border-radius: 50%; background: #1e293b;"></div>
              <div style="width: 5px; height: 5px; border-radius: 50%; background: #0ea5e9;"></div>
            </div>

            <!-- Interactive Screen Switcher Tabs -->
            <div style="display: flex; gap: 4px; background: rgba(255,255,255,0.06); padding: 4px; border-radius: 12px; margin-bottom: 12px;">
              <button onclick="switchMock('quran')" id="btn-m-quran" style="flex: 1; padding: 5px; font-size: 10.5px; border: none; background: rgba(56,189,248,0.25); color: #fff; font-weight: 600; border-radius: 8px; cursor: pointer;">📖 Kuran</button>
              <button onclick="switchMock('prayer')" id="btn-m-prayer" style="flex: 1; padding: 5px; font-size: 10.5px; border: none; background: transparent; color: var(--text-muted); font-weight: 600; border-radius: 8px; cursor: pointer;">🕌 Vakitler</button>
              <button onclick="switchMock('tasbih')" id="btn-m-tasbih" style="flex: 1; padding: 5px; font-size: 10.5px; border: none; background: transparent; color: var(--text-muted); font-weight: 600; border-radius: 8px; cursor: pointer;">📿 Zikir</button>
            </div>

            <!-- Screen 1: Quran Reader -->
            <div id="mock-quran" style="display: block;">
              <div style="background: rgba(18, 26, 45, 0.85); border: 1px solid var(--glass-border); border-radius: 18px; padding: 14px; margin-bottom: 10px;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                  <span style="font-size: 11px; font-weight: 700; color: var(--emerald);">1. Fâtiha Suresi</span>
                  <span style="font-size: 10px; color: var(--text-muted);">Mekki • 7 Ayet</span>
                </div>
                <div style="font-size: 15px; text-align: right; font-family: 'Amiri', serif; color: #f1f5f9; line-height: 1.8; margin-bottom: 8px;">
                  بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ
                </div>
                <div style="font-size: 11.5px; color: var(--text-secondary); line-height: 1.4;">
                  "Rahmân ve Rahîm olan Allah'ın adıyla."
                </div>
              </div>

              <div style="background: rgba(18, 26, 45, 0.85); border: 1px solid var(--glass-border); border-radius: 18px; padding: 14px;">
                <div style="font-size: 15px; text-align: right; font-family: 'Amiri', serif; color: #f1f5f9; line-height: 1.8; margin-bottom: 8px;">
                  الْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ
                </div>
                <div style="font-size: 11.5px; color: var(--text-secondary); line-height: 1.4;">
                  "Hamd, Âlemlerin Rabbi olan Allah'a mahsustur."
                </div>
              </div>
            </div>

            <!-- Screen 2: Prayer Times -->
            <div id="mock-prayer" style="display: none;">
              <div style="background: linear-gradient(135deg, rgba(16, 185, 129, 0.2), rgba(56, 189, 248, 0.15)); border: 1px solid rgba(16, 185, 129, 0.3); border-radius: 18px; padding: 14px; text-align: center; margin-bottom: 10px;">
                <div style="font-size: 11px; color: var(--text-muted); text-transform: uppercase;">Sıradaki Vakit: İkindi</div>
                <div style="font-size: 26px; font-weight: 800; color: #fff; margin: 4px 0;" id="live-countdown">01:42:15</div>
                <div style="font-size: 10.5px; color: #34d399;">Elazığ • Diyanet Uyumlu</div>
              </div>

              <div style="background: rgba(18, 26, 45, 0.85); border: 1px solid var(--glass-border); border-radius: 16px; padding: 10px 14px; font-size: 11.5px;">
                <div style="display: flex; justify-content: space-between; padding: 4px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                  <span>İmsak</span> <strong>04:45</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 4px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                  <span>Güneş</span> <strong>06:08</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 4px 0; border-bottom: 1px solid rgba(255,255,255,0.05);">
                  <span>Öğle</span> <strong>12:35</strong>
                </div>
                <div style="display: flex; justify-content: space-between; padding: 4px 0; color: var(--cyan); font-weight: bold;">
                  <span>İkindi</span> <strong>16:04</strong>
                </div>
              </div>
            </div>

            <!-- Screen 3: Interactive Tasbih -->
            <div id="mock-tasbih" style="display: none; text-align: center;">
              <div style="background: rgba(18, 26, 45, 0.85); border: 1px solid var(--glass-border); border-radius: 18px; padding: 16px;">
                <div style="font-size: 12px; color: var(--gold); font-weight: 600; margin-bottom: 6px;">Sübhânallâh</div>
                <div style="font-size: 38px; font-weight: 800; color: #fff; font-family: var(--font-mono);" id="tasbih-counter">33</div>
                <div style="font-size: 10.5px; color: var(--text-muted); margin-bottom: 12px;">Hedef: 33 / 99</div>
                
                <button onclick="incrementTasbih()" style="width: 72px; height: 72px; border-radius: 50%; background: linear-gradient(135deg, #10b981, #0284c7); border: none; color: #fff; font-size: 24px; cursor: pointer; box-shadow: 0 0 20px rgba(16, 185, 129, 0.4); margin: 0 auto; display: flex; align-items: center; justify-content: center;">
                  +1
                </button>
              </div>
            </div>

            <!-- Home Indicator Bar -->
            <div style="width: 110px; height: 4px; background: rgba(255, 255, 255, 0.3); border-radius: 99px; margin: 16px auto 4px;"></div>
          </div>
        </div>
      </div>
    </section>

    <!-- Key Features Grid -->
    <section id="features" style="padding: 60px 0;">
      <div style="text-align: center; max-width: 680px; margin: 0 auto 50px;">
        <div class="pill-badge" style="margin-bottom: 14px;">Zengin Fonksiyonlar</div>
        <h2 style="font-size: 34px; font-weight: 800; letter-spacing: -0.5px; margin-bottom: 14px;">
          Tek Uygulamada İhtiyacınız Olan <span class="gradient-text">Her Şey</span>
        </h2>
        <p style="color: var(--text-muted); font-size: 15px;">
          Gelişmiş mühendislik altyapısı, kesintisiz Diyanet senkronizasyonu ve kullanıcı dostu arayüz.
        </p>
      </div>

      <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 24px;">
        <!-- Card 1 -->
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg);">
          <div style="width: 48px; height: 48px; border-radius: 14px; background: rgba(16, 185, 129, 0.15); border: 1px solid rgba(16, 185, 129, 0.3); display: flex; align-items: center; justify-content: center; font-size: 24px; margin-bottom: 18px;">
            📖
          </div>
          <h3 style="font-size: 18px; font-weight: 700; margin-bottom: 10px;">48 Dilde Kuran-ı Kerim</h3>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6;">
            Arapça orijinal Mushaf hattı, kelime kelime mealler, tefsirler ve ünlü karilerden sesli tilavet dinleme.
          </p>
        </div>

        <!-- Card 2 -->
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg);">
          <div style="width: 48px; height: 48px; border-radius: 14px; background: rgba(56, 189, 248, 0.15); border: 1px solid rgba(56, 189, 248, 0.3); display: flex; align-items: center; justify-content: center; font-size: 24px; margin-bottom: 18px;">
            🕌
          </div>
          <h3 style="font-size: 18px; font-weight: 700; margin-bottom: 10px;">Diyanet Namaz Vakitleri</h3>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6;">
            T.C. Diyanet İşleri Başkanlığı ile tam uyumlu 81 il ve dünya vakitleri, kişiselleştirilebilir ezan alarmları.
          </p>
        </div>

        <!-- Card 3 -->
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg);">
          <div style="width: 48px; height: 48px; border-radius: 14px; background: rgba(245, 158, 11, 0.15); border: 1px solid rgba(245, 158, 11, 0.3); display: flex; align-items: center; justify-content: center; font-size: 24px; margin-bottom: 18px;">
            🧭
          </div>
          <h3 style="font-size: 18px; font-weight: 700; margin-bottom: 10px;">Hassas Kıble Pusulası</h3>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6;">
            GPS ve manyetik sensörlerle Kabe'ye yönelen, 360 derece canlı titreşimli yön bulma yardımcısı.
          </p>
        </div>

        <!-- Card 4 -->
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg);">
          <div style="width: 48px; height: 48px; border-radius: 14px; background: rgba(139, 92, 246, 0.15); border: 1px solid rgba(139, 92, 246, 0.3); display: flex; align-items: center; justify-content: center; font-size: 24px; margin-bottom: 18px;">
            📿
          </div>
          <h3 style="font-size: 18px; font-weight: 700; margin-bottom: 10px;">Dijital Zikirmatik & Tespih</h3>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6;">
            Namaz tesbihatları, günlük esma-ül hüsna ve özel dualarınızı kaydedip takip edebileceğiniz sayaçlar.
          </p>
        </div>

        <!-- Card 5 -->
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg);">
          <div style="width: 48px; height: 48px; border-radius: 14px; background: rgba(16, 185, 129, 0.15); border: 1px solid rgba(16, 185, 129, 0.3); display: flex; align-items: center; justify-content: center; font-size: 24px; margin-bottom: 18px;">
            🤝
          </div>
          <h3 style="font-size: 18px; font-weight: 700; margin-bottom: 10px;">Hatim & Dua Halkaları</h3>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6;">
            Topluluk üyeleriyle ortak hatim cüzleri paylaşın, tamamlanan hatimlerin dualarında bir araya gelin.
          </p>
        </div>

        <!-- Card 6 -->
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg);">
          <div style="width: 48px; height: 48px; border-radius: 14px; background: rgba(56, 189, 248, 0.15); border: 1px solid rgba(56, 189, 248, 0.3); display: flex; align-items: center; justify-content: center; font-size: 24px; margin-bottom: 18px;">
            📚
          </div>
          <h3 style="font-size: 18px; font-weight: 700; margin-bottom: 10px;">İlim Kütüphanesi & Hadis</h3>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6;">
            Kütüb-i Sitte hadis koleksiyonları, haftalık ilim bültenleri, özel gün/kandil mesajları ve rehberler.
          </p>
        </div>
      </div>
    </section>

    <!-- Google Play Developer & Policy Quick Access Hub -->
    <section style="padding: 50px 0;">
      <div class="glass" style="padding: 40px; border-radius: var(--radius-xl); background: linear-gradient(135deg, rgba(22, 32, 54, 0.8), rgba(15, 23, 42, 0.9)); border: 1px solid rgba(56, 189, 248, 0.2);">
        <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 20px; margin-bottom: 30px; border-bottom: 1px solid var(--glass-border); padding-bottom: 20px;">
          <div>
            <div class="pill-badge" style="margin-bottom: 8px;">Google Play Policy Center</div>
            <h2 style="font-size: 26px; font-weight: 800;">Google Play Store Geliştirici & Politika Merkezi</h2>
            <p style="color: var(--text-muted); font-size: 14px; margin-top: 4px;">
              Google Play inceleme ekibi ve kullanıcılarımız için tüm şeffaf yasal bağlantılar ve haklar.
            </p>
          </div>
          <div style="font-size: 12.5px; color: var(--emerald); font-family: var(--font-mono); background: rgba(16, 185, 129, 0.1); padding: 8px 14px; border-radius: 8px; border: 1px solid rgba(16, 185, 129, 0.25);">
            App ID: org.fikirogrencitoplulugu.app
          </div>
        </div>

        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px;">
          <a href="/privacy" style="text-decoration: none; color: inherit;" class="glass" style="padding: 20px; border-radius: var(--radius-md);">
            <div style="font-size: 22px; margin-bottom: 8px;">🛡️</div>
            <div style="font-weight: 700; font-size: 15px; color: #fff; margin-bottom: 4px;">Gizlilik Politikası</div>
            <div style="font-size: 12.5px; color: var(--text-muted);">Veri toplama, SDK'lar ve güvenlik standartları</div>
          </a>

          <a href="/prominent-disclosure" style="text-decoration: none; color: inherit;" class="glass" style="padding: 20px; border-radius: var(--radius-md);">
            <div style="font-size: 22px; margin-bottom: 8px;">📍</div>
            <div style="font-weight: 700; font-size: 15px; color: #fff; margin-bottom: 4px;">İzin & Açık Rıza</div>
            <div style="font-size: 12.5px; color: var(--text-muted);">Konum, alarm ve bildirim izinleri aydınlatması</div>
          </a>

          <a href="/delete-account" style="text-decoration: none; color: inherit;" class="glass" style="padding: 20px; border-radius: var(--radius-md);">
            <div style="font-size: 22px; margin-bottom: 8px;">🗑️</div>
            <div style="font-weight: 700; font-size: 15px; color: #ef4444; margin-bottom: 4px;">Hesap & Veri Silme</div>
            <div style="font-size: 12.5px; color: var(--text-muted);">Google Play zorunlu veri silme talebi formu</div>
          </a>

          <a href="/terms" style="text-decoration: none; color: inherit;" class="glass" style="padding: 20px; border-radius: var(--radius-md);">
            <div style="font-size: 22px; margin-bottom: 8px;">📜</div>
            <div style="font-weight: 700; font-size: 15px; color: #fff; margin-bottom: 4px;">Kullanım Koşulları</div>
            <div style="font-size: 12.5px; color: var(--text-muted);">Hizmet şartları ve topluluk kuralları</div>
          </a>

          <a href="/support" style="text-decoration: none; color: inherit;" class="glass" style="padding: 20px; border-radius: var(--radius-md);">
            <div style="font-size: 22px; margin-bottom: 8px;">💬</div>
            <div style="font-weight: 700; font-size: 15px; color: #fff; margin-bottom: 4px;">Destek & İletişim</div>
            <div style="font-size: 12.5px; color: var(--text-muted);">Soru, hata bildirimi ve destek formu</div>
          </a>
        </div>
      </div>
    </section>

    <!-- Client Script for Interactive Mockup -->
    <script>
      function switchMock(tab) {
        document.getElementById('mock-quran').style.display = 'none';
        document.getElementById('mock-prayer').style.display = 'none';
        document.getElementById('mock-tasbih').style.display = 'none';
        
        document.getElementById('btn-m-quran').style.background = 'transparent';
        document.getElementById('btn-m-quran').style.color = 'var(--text-muted)';
        document.getElementById('btn-m-prayer').style.background = 'transparent';
        document.getElementById('btn-m-prayer').style.color = 'var(--text-muted)';
        document.getElementById('btn-m-tasbih').style.background = 'transparent';
        document.getElementById('btn-m-tasbih').style.color = 'var(--text-muted)';

        if(tab === 'quran') {
          document.getElementById('mock-quran').style.display = 'block';
          document.getElementById('btn-m-quran').style.background = 'rgba(56,189,248,0.25)';
          document.getElementById('btn-m-quran').style.color = '#fff';
        } else if(tab === 'prayer') {
          document.getElementById('mock-prayer').style.display = 'block';
          document.getElementById('btn-m-prayer').style.background = 'rgba(16,185,129,0.25)';
          document.getElementById('btn-m-prayer').style.color = '#fff';
        } else if(tab === 'tasbih') {
          document.getElementById('mock-tasbih').style.display = 'block';
          document.getElementById('btn-m-tasbih').style.background = 'rgba(245,158,11,0.25)';
          document.getElementById('btn-m-tasbih').style.color = '#fff';
        }
      }

      let tasbihCount = 33;
      function incrementTasbih() {
        tasbihCount++;
        document.getElementById('tasbih-counter').innerText = tasbihCount;
      }
    </script>
    """
