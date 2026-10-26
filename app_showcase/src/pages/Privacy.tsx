import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, Lock, UserCheck, ArrowLeft, Mail, AlertCircle } from 'lucide-react';

const Privacy: React.FC = () => {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-10 lg:py-16 space-y-10">
      
      {/* Header */}
      <div className="space-y-4">
        <Link 
          to="/" 
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-emerald-400 transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Vitrine Dön</span>
        </Link>

        <div className="space-y-2">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full glass-pill text-emerald-400 text-xs font-semibold">
            <ShieldCheck className="w-3.5 h-3.5" />
            <span>Google Play & KVKK Uyumlu</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            Gizlilik Politikası (Privacy Policy)
          </h1>
          <p className="text-xs sm:text-sm text-slate-400">
            Son Güncelleme: 13 Ekim 2026 • Paket: <code className="text-emerald-400 font-mono">org.fikirogrencitoplulugu.app</code>
          </p>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="glass-panel rounded-2xl p-4 space-y-2 border border-emerald-500/20">
          <Lock className="w-5 h-5 text-emerald-400" />
          <h3 className="text-sm font-bold text-white">256-bit Şifreleme</h3>
          <p className="text-xs text-slate-400">Tüm iletişim HTTPS/TLS protokolü ile uçtan uca şifrelenir.</p>
        </div>
        <div className="glass-panel rounded-2xl p-4 space-y-2 border border-sky-500/20">
          <ShieldCheck className="w-5 h-5 text-sky-400" />
          <h3 className="text-sm font-bold text-white">Şeffaf Reklam & Filtre</h3>
          <p className="text-xs text-slate-400">Google AdMob ile desteklenir; alkol, kumar engellidir ve veriler satılmaz.</p>
        </div>
        <div className="glass-panel rounded-2xl p-4 space-y-2 border border-purple-500/20">
          <UserCheck className="w-5 h-5 text-purple-400" />
          <h3 className="text-sm font-bold text-white">Hesap Kontrolü</h3>
          <p className="text-xs text-slate-400">Verilerinizi ve hesabınızı dilediğiniz an tek tıkla silebilirsiniz.</p>
        </div>
      </div>

      {/* Detailed Legal Content */}
      <div className="glass-panel rounded-3xl p-6 sm:p-10 space-y-8 text-sm text-slate-300 leading-relaxed border border-white/10">
        
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">1. Giriş ve Kapsam</h2>
          <p>
            Bu Gizlilik Politikası, <strong>Fırat Üniversitesi Fikir Öğrenci Topluluğu</strong> ("Topluluk", "Biz") 
            tarafından geliştirilen <strong>FİKİR</strong> mobil uygulamasının (Paket Kimliği: <code className="text-emerald-300 font-mono">org.fikirogrencitoplulugu.app</code>) 
            kullanıcı verilerini nasıl topladığını, kullandığını ve koruduğunu açıklar.
          </p>
          <p>
            Uygulamamız, 6698 sayılı Kişisel Verilerin Korunması Kanunu (KVKK), Avrupa Birliği Genel Veri Koruma Tüzüğü (GDPR) 
            ve Google Play Geliştirici Programı Politikaları'na tam uyum sağlamayı taahhüt eder.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">2. Toplanan Veriler ve Kullanım Amaçları</h2>
          <div className="space-y-3 pl-3 border-l-2 border-emerald-500/30">
            <div>
              <strong className="text-white">a. Konum Bilgisi (ACCESS_FINE_LOCATION / COARSE):</strong>
              <p className="text-xs text-slate-400 mt-1">
                Yalnızca bulunduğunuz koordinatlara göre namaz vakitlerini ve kıble yönünü milisaniyelik hassasiyetle hesaplamak için kullanılır. 
                Konum bilginiz kesinlikle sunucularımıza kaydedilmez, profilinizle eşleştirilmez, reklam hedeflemesi amacıyla kullanılmaz veya üçüncü taraflarla paylaşılmaz.
              </p>
            </div>
            <div>
              <strong className="text-white">b. Hesap Bilgileri (İsteğe Bağlı):</strong>
              <p className="text-xs text-slate-400 mt-1">
                Hatim halkalarına katılmak ve yer işaretlerinizi cihazlar arası senkronize etmek isterseniz e-posta ve kullanıcı adı alınır. 
                Uygulama, hesap oluşturmadan da anonim olarak tüm temel özellikleriyle kullanılabilir.
              </p>
            </div>
            <div>
              <strong className="text-white">c. Bildirim İzni (POST_NOTIFICATIONS):</strong>
              <p className="text-xs text-slate-400 mt-1">
                Ezan vakti ve hatim hatırlatıcıları için kullanılır. Bildirim ayarları uygulama içinden istenildiği zaman kapatılabilir.
              </p>
            </div>
            <div>
              <strong className="text-white">d. Kamera, Mikrofon ve Takvim (İsteğe Bağlı Kullanıcı Eylemleri):</strong>
              <p className="text-xs text-slate-400 mt-1">
                Kamera izni seccade doğrulaması veya profil fotoğrafı için; mikrofon izni not defterinde sesli not kaydetmek için; takvim izni ise dini günleri ve etkinlikleri cihaz takviminize eklemek için yalnızca açık kullanıcı onayı ile kullanılır. Seccade doğrulaması cihaz üzerinde çalışan yerel yapay zeka modeli (Fast-TFLite) ile anlık işlenir; kamera görüntüleri kesinlikle kaydedilmez veya herhangi bir sunucuya aktarılmaz.
              </p>
            </div>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">3. Veri Güvenliği</h2>
          <p>
            Kişisel verilerinizin güvenliği en üst önceliğimizdir. Sunucularımız ve mobil uygulama arasındaki tüm veri iletişimi 
            güçlü SSL/TLS 1.3 şifreleme katmanı ile korunmaktadır. Veritabanımızda parolalar tek yönlü kriptografik hashleme algoritmaları 
            (Argon2 / PBKDF2) ile saklanır.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">4. Reklam Politikası ve Üçüncü Taraf Paylaşımı</h2>
          <p>
            FİKİR mobil uygulaması, kamu yararı ve eğitim gayesiyle geliştirilmekte olup tamamen ücretsizdir. 
            Sunucu altyapısı, API servisleri ve geliştirici mağaza lisans maliyetlerini karşılayabilmek adına 
            <strong> Google AdMob (Google Mobile Ads SDK)</strong> entegrasyonu barındırmaktadır.
          </p>
          <div className="p-4 rounded-xl bg-slate-900/80 border border-emerald-500/30 text-xs text-slate-300 space-y-2">
            <p className="font-bold text-emerald-300">Reklam ve Gizlilik İlkelerimiz:</p>
            <ul className="list-disc list-inside space-y-1 text-slate-300">
              <li><strong>İslami İçerik Koruması:</strong> Kumar, bahis, alkol, tütün, flört, yetişkin ve şiddet içerikli reklam kategorileri tüm modlarda zorunlu ve otomatik olarak filtrelenir/engellenir.</li>
              <li><strong>Kişiselleştirilmemiş Reklamlar:</strong> Hassas kullanıcı verileri veya GPS konum bilgileri asla reklam verenlerle paylaşılmaz ve reklam profillemesinde kullanılmaz.</li>
              <li><strong>Reklamları Kapatabilme & 3 Kademeli Mod Seçimi:</strong> Uygulama içi <em>Ayarlar &gt; Reklam Ayarları</em> menüsünden kullanıcılarımız dilerse 'Reklamları Göster' anahtarını kapatıp reklamları tamamen devre dışı bırakabilir veya "Az Reklam" (yalnızca sayfa altı banner), "Dengeli" (banner + liste arası) ya da "Tam Destek" modlarını özgürce seçebilir.</li>
              <li><strong>app-ads.txt Doğrulaması:</strong> Resmi web sitemizde yayınlanan <code>app-ads.txt</code> dosyasıyla IAB ve Google standartlarında yetkili reklam yayını güvence altındadır.</li>
            </ul>
          </div>
          <p className="text-xs text-slate-400">
            Kullanıcılarımızın hiçbir kişisel verisi üçüncü şahıslara veya veri simsarlarına satılmaz, kiralanmaz veya ticari amaçla devredilmez.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">5. Çocukların Gizliliği</h2>
          <p>
            Uygulamamız her yaştan kullanıcıya, özellikle çocuklara ve gençlere hitap eden temiz, ahlaki ve güvenli bir içeriğe sahiptir. 
            13 yaşından küçük çocuklardan bilerek herhangi bir kişisel veri toplamıyoruz.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">6. Hesap ve Veri Silme Hakkı (Google Play Zorunluluğu)</h2>
          <p>
            Google Play Kullanıcı Verileri Politikası uyarınca, kullanıcılarımız hesaplarını ve ilişkili tüm verilerini silme hakkına sahiptir. 
            Hesabınızı silmek için:
          </p>
          <ul className="list-disc list-inside text-xs text-slate-400 space-y-1 pl-2">
            <li>Uygulama içinde: <strong>Profil &gt; Ayarlar &gt; Hesabımı Sil</strong> adımlarını takip edebilirsiniz.</li>
            <li>Web üzerinden: Aşağıdaki silme talep formunu doldurabilirsiniz:</li>
          </ul>
          <div className="pt-2">
            <Link
              to="/delete-account"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 text-amber-300 text-xs font-bold transition-all"
            >
              <AlertCircle className="w-4 h-4" />
              <span>Hesap ve Veri Silme Sayfasına Git</span>
            </Link>
          </div>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">7. İletişim</h2>
          <p>
            Gizlilik politikamız veya kişisel verilerinizle ilgili sorularınız için bizimle doğrudan iletişime geçebilirsiniz:
          </p>
          <div className="flex flex-col sm:flex-row gap-3 pt-1">
            <a 
              href="mailto:toplulukfikir@gmail.com" 
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl glass-pill text-xs font-semibold text-slate-300 hover:text-white"
            >
              <Mail className="w-3.5 h-3.5 text-emerald-400" />
              <span>toplulukfikir@gmail.com</span>
            </a>
            <a 
              href="mailto:destek@fikirogrencitoplulugu.org.tr" 
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl glass-pill text-xs font-semibold text-slate-300 hover:text-white"
            >
              <Mail className="w-3.5 h-3.5 text-emerald-400" />
              <span>destek@fikirogrencitoplulugu.org.tr</span>
            </a>
          </div>
        </section>

      </div>

    </div>
  );
};

export default Privacy;
