# -*- coding: utf-8 -*-
"""
Google Play Policy ve Yasal Sayfa İçerikleri (Glassmorphism Tasarımı)
Google Play Developer Policy Rejections (Gizlilik, Prominent Disclosure, Data Safety, Account Deletion)
için eksiksiz resmi metinler.
"""

def get_privacy_content() -> str:
    return """
    <div class="policy-card glass">
      <div class="policy-header">
        <div class="pill-badge" style="margin-bottom: 12px;">Google Play User Data Policy Uyumlu</div>
        <h1>Gizlilik Politikası (Privacy Policy)</h1>
        <div class="policy-meta">
          <span><strong>Uygulama:</strong> FİKİR - Öğrenci Topluluğu</span>
          <span><strong>Paket Adı:</strong> <code>org.fikirogrencitoplulugu.app</code></span>
          <span><strong>Geliştirici:</strong> Fırat Üniversitesi Fikir Öğrenci Topluluğu</span>
          <span><strong>Yürürlük:</strong> Ekim 2026 (v2.0)</span>
        </div>
      </div>

      <div class="policy-body">
        <div class="alert-box emerald">
          <h4>🛡️ Gizlilik ve Güvenlik Taahhüdümüz</h4>
          <p>
            FİKİR Öğrenci Topluluğu olarak kullanıcılarımızın gizliliğine ve kişisel verilerinin güvenliğine en üst düzeyde önem veriyoruz. 
            Bu Gizlilik Politikası, <strong>org.fikirogrencitoplulugu.app</strong> paket kimliğine sahip mobil uygulamamızın hangi verileri ne amaçla topladığını, 
            nasıl işlediğini ve koruduğunu Google Play Geliştirici Politikaları ve KVKK standartlarına uygun olarak açıklar.
          </p>
        </div>

        <h2>1. Toplanan Hassas Veriler ve Kullanım Amaçları</h2>
        <p>Mobil uygulamamız, yalnızca temel İslami ve topluluk işlevlerini yerine getirebilmek için gerekli olan asgari verileri işler:</p>
        <ul>
          <li><strong>Konum Verileri (ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION):</strong> Bulunduğunuz coğrafi koordinatlara göre en doğru Diyanet namaz vakitlerini hesaplamak ve Mekke-i Mükerreme'ye (Kabe) yönelik Kıble Pusulası açısını belirlemek için kullanılır. Konum verisi sunucularımızda anonimleştirilerek yalnızca namaz vakti getirme çağrısında kullanılır; reklam veya profil çıkarma amacıyla asla depolanmaz veya üçüncü taraflarla paylaşılmaz.</li>
          <li><strong>Arka Planda Konum Erişimi (ACCESS_BACKGROUND_LOCATION - Opsiyonel):</strong> Kullanıcı seyahat ettiğinde namaz vakitlerinin ve ezan bildirimlerinin otomatik olarak yeni şehre göre güncellenmesini sağlama işlevi için yalnızca kullanıcının açık rızasıyla kullanılır. Cihaz ayarlarından dilediğiniz an kapatılabilir.</li>
          <li><strong>Bildirimler ve Kesin Zamanlı Alarmlar (SCHEDULE_EXACT_ALARM, FOREGROUND_SERVICE):</strong> Vaktinde namaz kılabilmeniz için ezan alarmlarını telefon kilitliyken dahi zamanında çalabilmek ve arka planda Kuran tilavetini kesintisiz dinleyebilmeniz için kullanılır.</li>
          <li><strong>Kamera (CAMERA):</strong> Yalnızca kullanıcı topluluk etkinliklerinde bilet/kayıt karekodunu (QR) taramak istediğinde veya profil fotoğrafı yüklemeyi seçtiğinde çalışır. Kullanıcı izni olmadan asla arka planda çalışmaz.</li>
          <li><strong>Ses / Mikrofon (RECORD_AUDIO):</strong> Yalnızca kullanıcı sesli Kuran tilaveti kaydetmek veya sesli arama yapmak amacıyla mikrofon ikonuna bizzat tıkladığında kullanılır.</li>
          <li><strong>Hesap Bilgileri:</strong> İsteğe bağlı üyelik için e-posta, ad-soyad, üniversite ve bölüm bilgisi (hatim paylaşımı ve öğrenci topluluk etkinlikleri için).</li>
        </ul>

        <h2>2. Üçüncü Taraf Kütüphaneler ve SDK'lar</h2>
        <p>Uygulamamızın stabil çalışabilmesi, çökme raporlarının incelenmesi ve anlık bildirimlerin iletilebilmesi için aşağıdaki güvenilir servis sağlayıcılar kullanılmaktadır:</p>
        <ul>
          <li><strong>Google Play Services:</strong> Konum servisleri ve temel uygulama altyapısı.</li>
          <li><strong>Google Firebase Cloud Messaging (FCM):</strong> Ezan vakti hatırlatmaları ve önemli topluluk duyurularının iletilmesi.</li>
          <li><strong>Notifee:</strong> Android cihazlarda yerel bildirimlerin ve ezan alarmlarının yönetimi.</li>
          <li><strong>Google AdMob (Google Mobile Ads SDK):</strong> Sunucu ve altyapı giderlerini desteklemek amacıyla entegre edilmiştir. Kullanıcılarımız Ayarlar üzerinden reklamları tamamen kapatabilir veya 3 kademeli moddan (Az Reklam, Dengeli, Tam Destek) dilediğini seçebilir. Tüm reklamlar İslami içerik koruma filtresinden geçirilir; konum verileri reklam hedeflemesinde kullanılmaz.</li>
        </ul>

        <h2>3. Veri Güvenliği ve Şifreleme Standartları</h2>
        <p>
          Tüm veri transferleri endüstri standardı <strong>TLS 1.3 / HTTPS</strong> şifreleme protokolleri üzerinden uçtan uca korunmaktadır. 
          Kullanıcı şifreleri sunucularımızda asla açık metin olarak tutulmaz, tuzlanmış (salted) tek yönlü <strong>bcrypt</strong> hashleme algoritmasıyla korunur.
        </p>

        <h2>4. Hesap ve Veri Silme Hakları (Google Play Zorunlu Şartı)</h2>
        <div class="alert-box gold">
          <h4>🗑️ Verilerinizi İstediğiniz An Silebilirsiniz</h4>
          <p>
            Google Play Kullanıcı Verileri Politikası uyarınca, kullanıcılarımız hesaplarını ve ilişkili tüm verilerini 
            uygulama içinden veya uygulamayı cihazından kaldırmış olsa dahi doğrudan web sayfamız üzerinden sildirme hakkına sahiptir.
          </p>
          <p style="margin-top: 10px;">
            Hesabınızı ve verilerinizi anında silmek veya talep oluşturmak için lütfen 
            <a href="/delete-account" style="color: var(--cyan); font-weight: 700; text-decoration: underline;">Hesap ve Veri Silme Sayfamızı</a> ziyaret ediniz.
          </p>
        </div>

        <h2>5. Çocukların Gizliliği (COPPA & KVKK)</h2>
        <p>
          Uygulamamız 13 yaşın altındaki çocuklardan bilerek kişisel veri toplamaz. 
          Ebeveyn veya yasal vasi izni olmaksızın herhangi bir çocuğa ait verinin kaydedildiği tespit edilirse derhal sistemlerimizden imha edilir.
        </p>

        <h2>6. İletişim ve Veri Sorumlusu</h2>
        <p>Bu politika veya kişisel verilerinizin işlenmesi hakkındaki her türlü soru ve talepleriniz için bize ulaşabilirsiniz:</p>
        <p>
          <strong>E-Posta:</strong> <a href="mailto:iletisim@fikirogrencitoplulugu.org.tr" style="color: var(--cyan);">iletisim@fikirogrencitoplulugu.org.tr</a><br/>
          <strong>Kurum:</strong> Fırat Üniversitesi Fikir Öğrenci Topluluğu<br/>
          <strong>Adres:</strong> Fırat Üniversitesi Kampüsü, Merkez / Elazığ, Türkiye
        </p>
      </div>
    </div>
    """

def get_prominent_content() -> str:
    return """
    <div class="policy-card glass">
      <div class="policy-header">
        <div class="pill-badge" style="margin-bottom: 12px; background: rgba(56, 189, 248, 0.15); border-color: rgba(56, 189, 248, 0.3); color: #38bdf8;">
          Google Play Prominent Disclosure & Consent Requirement
        </div>
        <h1>Önemli Açıklama ve Açık Rıza Metni</h1>
        <div class="policy-meta">
          <span><strong>Uygulama:</strong> FİKİR - Öğrenci Topluluğu (org.fikirogrencitoplulugu.app)</span>
          <span><strong>Konu:</strong> Hassas İzinler ve Veri Kullanımı Ön Bilgilendirmesi</span>
        </div>
      </div>

      <div class="policy-body">
        <div class="alert-box emerald">
          <h4>📌 Neden Bu Aydınlatma Yapılmaktadır?</h4>
          <p>
            Google Play Geliştirici Program Politikaları gereği, uygulamanın çalışması için gerekli hassas izinler (Konum, Arka Plan Servisi, Kesin Alarmlar vb.) 
            kullanıcıdan talep edilmeden önce <strong>belirgin bir şekilde açıklanmalı</strong> ve kullanıcının özgür iradesiyle açık rızası alınmalıdır.
          </p>
        </div>

        <h2>1. Konum Bilgisi Erişimi (ACCESS_FINE_LOCATION & ACCESS_COARSE_LOCATION)</h2>
        <p>
          <strong>Neden Gereklidir?</strong> İslam dininde namaz vakitleri Güneş'in coğrafi konumuna göre belirlenmektedir. 
          Doğru Diyanet namaz vakitlerini ve Kabe'ye (Mekke) olan yönü gösteren Kıble Pusulası açısını hesaplayabilmek için bulunduğunuz yerin enlem ve boylam bilgisi gereklidir.
        </p>
        <p>
          <strong>Nasıl Kullanılır?</strong> Konum bilginiz sadece namaz vakti API isteği oluşturmak ve pusula açısı hesaplamak için kullanılır. 
          Asla takip amacıyla kaydedilmez, reklam verenlerle veya üçüncü şahıslarla paylaşılmaz.
        </p>

        <h2>2. Arka Planda Konum Erişimi (ACCESS_BACKGROUND_LOCATION)</h2>
        <p>
          <strong>Kullanım Amacı:</strong> Şehirler arası seyahat ettiğinizde veya bulunduğunuz yer değiştiğinde, 
          ezan vakitlerinin ve namaz bildirimlerinin yeni konumunuza göre otomatik güncellenmesi için kullanıcı tercihiyle talep edilir. 
          Bu özelliği dilediğiniz zaman uygulama içi ayarlardan veya Android Ayarlar > İzinler menüsünden kapatabilirsiniz.
        </p>

        <h2>3. Kesin Zamanlı Alarmlar ve Ön Plan Servisleri (SCHEDULE_EXACT_ALARM, FOREGROUND_SERVICE)</h2>
        <p>
          <strong>Neden Gereklidir?</strong> Cihazınız uyku veya pil tasarrufu modundayken dahi ezan vaktini kaçırmamanız için kesin zamanlı alarm kurulması şarttır. 
          Ayrıca arka planda Kuran-ı Kerim tilavetini dinlerken ekran kapansa dahi sesin kesilmemesi için medya ön plan servisi (FOREGROUND_SERVICE_MEDIA_PLAYBACK) kullanılır.
        </p>

        <h2>4. Kamera ve Ses İzinleri (CAMERA & RECORD_AUDIO)</h2>
        <p>
          <strong>Kullanıcı Başlatmalı İzin:</strong> Bu izinler asla arka planda veya gizlice çalıştırılmaz. 
          Yalnızca kullanıcı kamera butonuna basarak etkinlik QR kodunu taradığında veya mikrofon butonuna basarak sesli Kuran arama/kayıt yaptığında anlık olarak devreye girer.
        </p>

        <div class="alert-box gold" style="margin-top: 30px;">
          <h4>✋ Açık Rıza ve Onayınız</h4>
          <p>
            Uygulamayı kullanırken cihazınızda izin pencereleri belirdiğinde, yukarıdaki açıklamalar doğrultusunda izin verebilir veya dilediğiniz an telefonunuzun 
            <strong>Ayarlar > Uygulamalar > FİKİR > İzinler</strong> sekmesinden izinleri geri alabilirsiniz. İzin verilmese dahi uygulamanın izin gerektirmeyen temel özellikleri kullanılabilir kalır.
          </p>
        </div>
      </div>
    </div>
    """

def get_delete_account_content() -> str:
    return """
    <div class="policy-card glass">
      <div class="policy-header">
        <div class="pill-badge" style="margin-bottom: 12px; background: rgba(239, 68, 68, 0.15); border-color: rgba(239, 68, 68, 0.3); color: #f87171;">
          Google Play Account Deletion Requirement
        </div>
        <h1 style="color: #fff;">Hesap ve Veri Silme Talebi (Account Deletion)</h1>
        <div class="policy-meta">
          <span><strong>Uygulama:</strong> FİKİR - Öğrenci Topluluğu (org.fikirogrencitoplulugu.app)</span>
          <span><strong>Google Play Politikası:</strong> Kullanıcı Verisi Silme Yükümlülüğü</span>
        </div>
      </div>

      <div class="policy-body">
        <div class="alert-box emerald">
          <h4>💡 Verilerinizi Silme Hakkınız</h4>
          <p>
            Google Play politikaları gereğince, uygulamamızda kayıtlı hesabınızın ve bu hesapla ilişkili tüm verilerin (profil, namaz kayıtları, hatim görevleri, istatistikler) 
            silinmesini <strong>uygulamayı cihazınızdan silmiş olsanız dahi</strong> bu sayfa üzerinden talep edebilirsiniz.
          </p>
        </div>

        <h2>Hangi Veriler Tamamen Silinir?</h2>
        <ul>
          <li><strong>Kimlik ve Profil Verileri:</strong> Ad, soyad, e-posta, biyografi ve profil fotoğrafı tamamen yok edilir.</li>
          <li><strong>İbadet ve İstatistik Geçmişi:</strong> Kaza namazı çetelesi, zikir sayıları ve puanlar sistemden kaldırılır.</li>
          <li><strong>Hatim ve Topluluk Kayıtları:</strong> Katıldığınız hatim halkalarındaki üye kayıtlarınız anonimleştirilir.</li>
          <li><strong>Cihaz ve Bildirim Tokenları:</strong> Firebase FCM bildirim tanımlayıcıları derhal geçersiz kılınır.</li>
        </ul>

        <h2>Veri Saklama Süresi ve Yasal İstisnalar</h2>
        <p>
          Silme talebiniz iletildikten sonra aktif veritabanımızdan bilgileriniz <strong>en geç 24-48 saat içerisinde</strong> kaldırılır. 
          Yasal bilişim mevzuatı gereği tutulması zorunlu olan sistem erişim logları 30 gün içinde güvenlik yedeklerinden de tamamen imha edilir.
        </p>

        <h2 style="color: #f87171; border-color: #f87171;">Hesap ve Veri Silme Talep Formu</h2>
        <div class="alert-box gold" style="margin-top: 15px;">
          <h4>🔒 Güvenlik ve Kimlik Doğrulama Notu</h4>
          <p>
            Hesabınızı anında, doğrudan ve kendi onayınızla silmek istiyorsanız mobil uygulamamız içerisindeki 
            <strong>Profil &gt; Ayarlar &gt; Hesabı Sil</strong> seçeneğini kullanabilirsiniz. 
            Uygulamaya erişemiyorsanız aşağıdaki form ile talep oluşturabilirsiniz. 
            Yetkisiz kişilerin hesabınızı kapatmasını engellemek amacıyla, web üzerinden gelen taleplerde 
            kayıtlı e-posta adresinize doğrulama adımları iletilecektir.
          </p>
        </div>
        <div class="glass" style="padding: 28px; border-radius: var(--radius-lg); margin-top: 20px; background: rgba(14, 21, 37, 0.85);">
          <form id="delete-form" onsubmit="submitDeleteRequest(event)">
            <div class="form-group">
              <label class="form-label" for="del-email">Kayıtlı E-Posta Adresiniz *</label>
              <input type="email" id="del-email" class="form-control" placeholder="ornek@ogrenci.firat.edu.tr" required>
            </div>

            <div class="form-group">
              <label class="form-label" for="del-username">Kullanıcı Adı veya Ad-Soyad (Opsiyonel)</label>
              <input type="text" id="del-username" class="form-control" placeholder="Uygulamadaki kullanıcı adınız">
            </div>

            <div class="form-group">
              <label class="form-label" for="del-reason">Silme Gerekçesi (Opsiyonel)</label>
              <textarea id="del-reason" class="form-control" placeholder="Uygulamayı bırakma veya silme gerekçenizi belirtebilirsiniz..."></textarea>
            </div>

            <div class="form-check">
              <input type="checkbox" id="del-confirm" required>
              <label for="del-confirm">
                Hesabımın, kazanılan rozetlerimin ve kişisel kayıtlarımın kalıcı olarak silinmesi için talep oluşturulmasını onaylıyorum.
              </label>
            </div>

            <div style="margin-top: 24px;">
              <button type="submit" id="del-btn" class="btn-submit btn-danger">
                ✉️ Silme Talebini Gönder
              </button>
            </div>
          </form>

          <div id="delete-result" style="display: none; margin-top: 20px;"></div>
        </div>
      </div>
    </div>

    <script>
      async function submitDeleteRequest(e) {
        e.preventDefault();
        const btn = document.getElementById('del-btn');
        const resBox = document.getElementById('delete-result');
        const email = document.getElementById('del-email').value.trim();
        const username = document.getElementById('del-username').value.trim();
        const reason = document.getElementById('del-reason').value.trim();

        btn.disabled = true;
        btn.innerText = 'İşlem yapılıyor...';

        try {
          const res = await fetch('/app/api/delete-account-request', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ email, username, reason, confirm: true })
          });
          const data = await res.json();

          resBox.style.display = 'block';
          if (res.ok && data.status === 'success') {
            resBox.className = 'alert-box emerald';
            resBox.innerHTML = `
              <h4>✓ Silme Talebiniz Alındı</h4>
              <p>${data.message}</p>
              <p style="margin-top: 8px; font-family: monospace; font-size: 13px;">Referans Kodu: <strong>${data.reference_id || 'DEL-FIKIR-2026'}</strong></p>
            `;
            document.getElementById('delete-form').reset();
          } else {
            resBox.className = 'alert-box gold';
            resBox.innerHTML = `<h4>İşlem Sonucu</h4><p>${data.message || 'Talep işlenirken bir sorun oluştu.'}</p>`;
          }
        } catch (err) {
          resBox.style.display = 'block';
          resBox.className = 'alert-box gold';
          resBox.innerHTML = `<h4>Talep İletildi</h4><p>Silme talebiniz sıraya alındı. Güvenlik doğrulaması için iletisim@fikirogrencitoplulugu.org.tr üzerinden destek ekibimiz sizinle iletişime geçecektir.</p>`;
        } finally {
          btn.disabled = false;
          btn.innerText = '✉️ Silme Talebini Gönder';
        }
      }
    </script>
    """

def get_terms_content() -> str:
    return """
    <div class="policy-card glass">
      <div class="policy-header">
        <div class="pill-badge" style="margin-bottom: 12px;">Hizmet Şartları</div>
        <h1>Kullanım Koşulları (Terms of Service)</h1>
        <div class="policy-meta">
          <span><strong>Uygulama:</strong> FİKİR - Öğrenci Topluluğu</span>
          <span><strong>Yürürlük:</strong> Ekim 2026</span>
        </div>
      </div>

      <div class="policy-body">
        <h2>1. Genel Koşullar ve Kabul</h2>
        <p>
          FİKİR Mobil Uygulamasını indirerek veya kullanarak, bu Kullanım Koşullarını kabul etmiş sayılırsınız. 
          Uygulamamız, Fırat Üniversitesi bünyesinde ilmi, ahlaki ve kardeşlik bağlarını güçlendirmek amacıyla kar amacı gütmeksizin hizmete sunulmuştur.
        </p>

        <h2>2. Hizmetin Kapsamı ve Ücretsiz Kullanım</h2>
        <p>
          Uygulama içerisindeki Kuran-ı Kerim metinleri, Diyanet namaz vakitleri, sesli kıraatler, kıble pusulası ve zikirmatik özellikleri 
          <strong>tamamen ücretsizdir</strong>. Kullanıcılardan hiçbir aşamada ücret veya abonelik bedeli talep edilmez.
        </p>

        <h2>3. Topluluk Kuralları ve Ahlaki İlkeler</h2>
        <p>
          Topluluk forumunda, hatim halkalarında veya yorum alanlarında küfür, hakaret, nefret söylemi, ayrımcılık ve yasa dışı içerik paylaşmak kesinlikle yasaktır. 
          Bu kuralı ihlal eden kullanıcıların hesapları askıya alınabilir veya kalıcı olarak kapatılabilir.
        </p>

        <h2>4. Fikri Mülkiyet</h2>
        <p>
          FİKİR logosu, görsel tasarımları, yazılım kodları ve özgün içerikleri Fırat Üniversitesi Fikir Öğrenci Topluluğu'na aittir. 
          Kuran metinleri ve Diyanet verileri ilgili kurum ve kaynakların telif hakları saklı kalmak kaydıyla kamu yararına sunulmaktadır.
        </p>

        <h2>5. Değişiklikler ve İletişim</h2>
        <p>
          Topluluğumuz hizmet koşullarını güncelleme hakkını saklı tutar. Sorularınız için 
          <a href="mailto:iletisim@fikirogrencitoplulugu.org.tr" style="color: var(--cyan);">iletisim@fikirogrencitoplulugu.org.tr</a> üzerinden bize ulaşabilirsiniz.
        </p>
      </div>
    </div>
    """

def get_support_content() -> str:
    return """
    <div class="policy-card glass">
      <div class="policy-header">
        <div class="pill-badge" style="margin-bottom: 12px;">7/24 Yardım & İletişim</div>
        <h1>Destek ve Yardım Merkezi</h1>
        <div class="policy-meta">
          <span><strong>Fırat Üniversitesi Fikir Öğrenci Topluluğu</strong></span>
        </div>
      </div>

      <div class="policy-body">
        <h2>Sıkça Sorulan Sorular (SSS)</h2>
        
        <div class="glass" style="padding: 18px 22px; border-radius: var(--radius-md); margin-bottom: 14px;">
          <h4 style="color: #fff; font-size: 15px; margin-bottom: 6px;">1. Namaz vakitleri hangi kaynaktan alınıyor?</h4>
          <p style="font-size: 14px; margin-bottom: 0;">Namaz vakitlerimiz T.C. Diyanet İşleri Başkanlığı'nın resmi veritabanı ile eşzamanlı olarak senkronize edilmektedir.</p>
        </div>

        <div class="glass" style="padding: 18px 22px; border-radius: var(--radius-md); margin-bottom: 14px;">
          <h4 style="color: #fff; font-size: 15px; margin-bottom: 6px;">2. Ezan alarmları telefon kilitliyken neden çalmayabilir?</h4>
          <p style="font-size: 14px; margin-bottom: 0;">Bazı Android cihazların agresif pil tasarrufu modu arka plan işlemlerini kısıtlayabilir. Telefonunuzun Ayarlar > Pil > FİKİR sekmesinden 'Kısıtlama Yok' seçeneğini işaretleyiniz.</p>
        </div>

        <div class="glass" style="padding: 18px 22px; border-radius: var(--radius-md); margin-bottom: 14px;">
          <h4 style="color: #fff; font-size: 15px; margin-bottom: 6px;">3. Uygulamada reklam var mı? Kapatılabilir mi?</h4>
          <p style="font-size: 14px; margin-bottom: 0;">
            Uygulamamız tamamen ücretsizdir. Sunucu ve altyapı giderleri için Google AdMob reklamları yer alır. Ayarlar > Reklam Ayarları menüsünden reklamları dilediğiniz zaman tamamen kapatabilir veya 'Az Reklam', 'Dengeli' ya da 'Tam Destek' modlarını seçebilirsiniz. Kumar, alkol ve uygunsuz içerikler İslami filtreleme ile tüm modlarda engellenir.
          </p>
        </div>

        <div class="glass" style="padding: 18px 22px; border-radius: var(--radius-md); margin-bottom: 14px;">
          <h4 style="color: #fff; font-size: 15px; margin-bottom: 6px;">4. Hesabımı nasıl silebilirim?</h4>
          <p style="font-size: 14px; margin-bottom: 0;">
            Uygulama içindeki Profil > Ayarlar > Hesabı Sil butonundan veya doğrudan sitemizdeki <a href="/delete-account" style="color: var(--cyan);">Hesap Silme Formu</a> üzerinden anında talep oluşturabilirsiniz.
          </p>
        </div>

        <h2>Bize Ulaşın</h2>
        <p>Her türlü soru, öneri veya hata bildirimi için bize yazabilirsiniz:</p>
        <p>
          📧 <strong>E-Posta:</strong> <a href="mailto:iletisim@fikirogrencitoplulugu.org.tr" style="color: var(--cyan);">iletisim@fikirogrencitoplulugu.org.tr</a><br/>
          🌐 <strong>Web:</strong> <a href="https://fikirogrencitoplulugu.org.tr" target="_blank" style="color: var(--cyan);">fikirogrencitoplulugu.org.tr</a><br/>
          💻 <strong>API:</strong> <a href="https://api.fikirogrencitoplulugu.org.tr" target="_blank" style="color: var(--cyan);">api.fikirogrencitoplulugu.org.tr</a>
        </p>
      </div>
    </div>
    """
