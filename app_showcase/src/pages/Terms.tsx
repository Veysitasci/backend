import React from 'react';
import { Link } from 'react-router-dom';
import { FileText, ArrowLeft, CheckCircle2 } from 'lucide-react';

const Terms: React.FC = () => {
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
            <FileText className="w-3.5 h-3.5" />
            <span>Kullanıcı Sözleşmesi</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            Kullanım Koşulları (Terms of Service)
          </h1>
          <p className="text-xs sm:text-sm text-slate-400">
            Son Güncelleme: 13 Ekim 2026 • Fırat Üniversitesi Fikir Öğrenci Topluluğu
          </p>
        </div>
      </div>

      {/* Content */}
      <div className="glass-panel rounded-3xl p-6 sm:p-10 space-y-8 text-sm text-slate-300 leading-relaxed border border-white/10">
        
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">1. Genel Hükümler</h2>
          <p>
            FİKİR mobil uygulamasını kullanarak bu Kullanım Koşulları'nı kabul etmiş sayılırsınız. 
            Uygulamamız, öğrencilere ve tüm kullanıcılara ilmi, dini ve ahlaki içerikleri en modern dijital standartlarda 
            ücretsiz olarak sunmayı amaçlamaktadır.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">2. Hizmetin Kapsamı ve Amacı</h2>
          <ul className="space-y-2 text-xs text-slate-400 pl-1">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>Kuran-ı Kerim metinleri, tefsirleri ve sesli tilavetleri dini ve eğitim amaçlıdır.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>Namaz vakitleri ve imsakiye hesaplamaları Diyanet İşleri Başkanlığı takvimleriyle tam uyumludur.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>Kıble pusulası cihazınızın donanımsal manyetik sensörlerine göre çalışır; çevresel manyetik alanlardan etkilenebilir.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <span>Uygulama içi kütüphane, sanal müze, zikirmatik ve eğitici İslami mini oyunlar kamu yararı ve eğitim amaçlı sunulur.</span>
            </li>
          </ul>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">3. Ücretsiz Hizmet Modeli ve Reklam Politikası</h2>
          <p>
            FİKİR Mobil tamamen ücretsiz bir projedir; hiçbir abonelik, ücretli kilitli içerik veya zorunlu ödeme bulunmaz. 
            Sunucu altyapısı, API ve geliştirme giderlerini karşılamaya katkı amacıyla Google AdMob reklamları yer almaktadır.
          </p>
          <p className="text-xs text-slate-400">
            Kullanıcı kontrolü esastır: Uygulama içi <em>Ayarlar &gt; Reklam Ayarları</em> bölümünden 'Reklamları Göster' seçeneğini dilediğiniz zaman kapatabilir veya 3 kademeli yoğunluk modu (Az Reklam, Dengeli, Tam Destek) arasından seçim yapabilirsiniz. Tüm reklamlarda katı İslami içerik koruma filtreleri zorunlu olarak uygulanır.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">4. Kullanıcı Davranış Kuralları</h2>
          <p>
            Topluluk hatim halkaları ve etkileşim alanlarında diğer kullanıcılara saygılı davranmak, ahlak ve edep sınırlarını 
            korumak esastır. Sistem güvenliğini zedeleyecek tersine mühendislik veya saldırı girişimleri yasaktır.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">5. Fikri Mülkiyet</h2>
          <p>
            Kuran-ı Kerim ayetleri ve mealleri kamuya açık kutsal değerlerdir. Uygulama arayüz tasarımı, logo ve özgün kodlar 
            Fırat Üniversitesi Fikir Öğrenci Topluluğu'na aittir ve eğitim/vakıf ruhuyla açık kaynak olarak paylaşılmaktadır.
          </p>
        </section>

        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">6. Değişiklikler</h2>
          <p>
            Koşullar zaman zaman güncellenebilir. Önemli değişiklikler uygulama içerisinden kullanıcılara bildirilecektir.
          </p>
        </section>

      </div>

    </div>
  );
};

export default Terms;
