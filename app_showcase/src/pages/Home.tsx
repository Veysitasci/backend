import React from 'react';
import { Link } from 'react-router-dom';
import { 
  Download, 
  BookOpen, 
  Clock, 
  Compass, 
  ShieldCheck, 
  Users, 
  Sparkles, 
  ArrowRight, 
  CheckCircle2, 
  Layers, 
  ChevronDown,
  Smartphone,
  Gamepad2,
  Palette,
  Calculator,
  Cpu,
  MessageSquare
} from 'lucide-react';
import fikirLogo from '../assets/Fikir_Logo.png';
import { PhoneMockup } from '../components/PhoneMockup';
import { GooglePrayerTimesWidget } from '../components/GooglePrayerTimesWidget';

const GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app";

const Home: React.FC = () => {
  return (
    <div className="space-y-24 sm:space-y-32">
      
      {/* ==================== HERO SECTION ==================== */}
      <section className="relative pt-12 pb-16 lg:pt-20 lg:pb-24 overflow-hidden">
        
        {/* Glow ambient effects */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-emerald-500/10 rounded-full blur-[140px] pointer-events-none" />
        <div className="absolute top-1/4 right-1/4 w-[400px] h-[400px] bg-sky-500/10 rounded-full blur-[120px] pointer-events-none" />

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
            
            {/* Left Column: Text & CTA */}
            <div className="lg:col-span-7 space-y-6 text-center lg:text-left">
              
              {/* Badge */}
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full glass-pill border border-emerald-500/30 text-emerald-300 text-xs font-semibold shadow-[0_0_20px_rgba(16,185,129,0.15)] animate-fade-in">
                <img src={fikirLogo} alt="Fikir Logo" className="w-4 h-4 object-contain rounded" />
                <span>Google Play Store'da Yayında • Tamamen Ücretsiz & Şeffaf Reklam Modları</span>
              </div>

              {/* Title */}
              <h1 className="text-4xl sm:text-5xl xl:text-6xl font-black text-white tracking-tight leading-[1.15]">
                İlmi ve Kuran'ı <br className="hidden sm:inline" />
                <span className="bg-gradient-to-r from-emerald-400 via-teal-300 to-sky-400 bg-clip-text text-transparent">
                  Yaşatan Mobil Dünya
                </span>
              </h1>

              {/* Description */}
              <p className="text-base sm:text-lg text-slate-300 max-w-2xl mx-auto lg:mx-0 leading-relaxed font-normal">
                Fırat Üniversitesi Fikir Öğrenci Topluluğu'nun resmi mobil uygulamasıyla 
                <strong> 48 dilde Kuran-ı Kerim</strong>, Diyanet uyumlu namaz vakitleri, hassas kıble pusulası, 
                dijital zikirmatik, hatim halkaları ve masaüstü widget'ı cebinizde.
              </p>

              {/* Action Buttons (Balanced) */}
              <div className="flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-3 sm:gap-4 pt-2">
                <a
                  href={GOOGLE_PLAY_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-xl text-sm font-bold text-white bg-gradient-to-r from-emerald-600 via-emerald-500 to-teal-600 hover:from-emerald-500 hover:to-teal-500 border border-emerald-400/30 shadow-[0_0_25px_rgba(16,185,129,0.35)] hover:shadow-[0_0_35px_rgba(16,185,129,0.55)] transition-all duration-300 transform active:scale-95"
                >
                  <Download className="w-4 h-4 text-emerald-100" />
                  <span>Google Play'den İndir</span>
                </a>

                <a
                  href="#features"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-3.5 rounded-xl text-sm font-semibold text-slate-200 glass-pill hover:bg-white/[0.08] hover:text-white border border-white/10 transition-all duration-200"
                >
                  <span>Özellikleri Keşfet</span>
                  <ChevronDown className="w-4 h-4 text-slate-400" />
                </a>

                <Link
                  to="/privacy"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 px-4 py-3.5 rounded-xl text-xs font-medium text-slate-400 hover:text-emerald-300 transition-colors"
                >
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  <span>Play Store Güvenlik</span>
                </Link>
              </div>

              {/* Highlights pills */}
              <div className="pt-4 flex flex-wrap items-center justify-center lg:justify-start gap-4 text-xs text-slate-400">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> 48 Dilde Kuran Mealleri
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> Diyanet Vakitleri & Ezan
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" /> İslami Filtreli 3 Reklam Modu
                </span>
              </div>

            </div>

            {/* Right Column: Live Interactive Smartphone Mockup */}
            <div className="lg:col-span-5 flex justify-center">
              <PhoneMockup />
            </div>

          </div>
        </div>
      </section>

      {/* ==================== CANLI GOOGLE NAMAZ VAKİTLERİ SECTION ==================== */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10 -mt-8 sm:-mt-12">
        <GooglePrayerTimesWidget />
      </section>

      {/* ==================== FEATURES SECTION ==================== */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10 scroll-mt-28">
        
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto space-y-3 mb-16">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full glass-pill text-emerald-400 text-xs font-semibold">
            <Layers className="w-3.5 h-3.5" />
            <span>Kapsamlı & Özgün Deneyim</span>
          </div>
          <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            Müminin Günlük Hayatını Kolaylaştıran <br className="hidden sm:inline" />
            <span className="bg-gradient-to-r from-emerald-400 to-sky-400 bg-clip-text text-transparent">
              Zengin Özellikler
            </span>
          </h2>
          <p className="text-sm sm:text-base text-slate-400">
            Tüm içerikler doğrudan Diyanet İşleri Başkanlığı ve güvenilir ilmi kaynaklar esas alınarak tasarlanmıştır.
          </p>
        </div>

        {/* Bento Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          
          {/* Card 1 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <BookOpen className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              48 Dilde Kuran-ı Kerim & Tefsir
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Farklı dillerde güvenilir mealler, orijinal Mushaf hatları, kelime mealleri ve dünyaca ünlü karilerden sesli tilavetler.
            </p>
            <div className="text-[11px] font-semibold text-emerald-400/90 pt-1 flex items-center gap-1">
              <span>Sesli Kıraat & Ayet Paylaşımı</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 2 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-sky-400">
              <Clock className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Diyanet Namaz Vakitleri & Ezan
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Bulunduğunuz konuma göre milisaniyelik hassasiyetle vakit hesaplama, ezan vakti bildirimleri ve vakit öncesi sessiz hatırlatıcılar.
            </p>
            <div className="text-[11px] font-semibold text-sky-400/90 pt-1 flex items-center gap-1">
              <span>GPS Hassasiyeti & Hatırlatıcılar</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 3 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <Compass className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Canlı Kıble Pusulası
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Manyetik sensör ve GPS desteğiyle Mekke / Kabe istikametini anlık ve hatasız tespit eden yüksek duyarlıklı pusula arayüzü.
            </p>
            <div className="text-[11px] font-semibold text-amber-400/90 pt-1 flex items-center gap-1">
              <span>Sapmasız Yön Belirleme</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 4 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-teal-500/10 border border-teal-500/30 flex items-center justify-center text-teal-400">
              <Sparkles className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Akıllı Zikirmatik & Esmaü'l Hüsna
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Titreşimli geri bildirim, sesli sayaç, özel zikir listeleri ve Allah'ın 99 ismi ile faziletlerini içeren kapsamlı rehber.
            </p>
            <div className="text-[11px] font-semibold text-teal-400/90 pt-1 flex items-center gap-1">
              <span>Haptik Titreşim & Kayıt</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 5 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-purple-500/10 border border-purple-500/30 flex items-center justify-center text-purple-400">
              <Users className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Topluluk Hatim Halkaları
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Dünyanın ve Türkiye'nin dört bir yanındaki kardeşlerinizle birlikte cüz paylaşımı yapabilir, online hatim halkalarına katılabilirsiniz.
            </p>
            <div className="text-[11px] font-semibold text-purple-400/90 pt-1 flex items-center gap-1">
              <span>Kardeşlik Paylaşımı</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 6 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-blue-500/10 border border-blue-500/30 flex items-center justify-center text-blue-400">
              <Smartphone className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Masaüstü Widget & Kilit Ekranı Sayacı
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Android ana ekranınıza 'FİKİR Vakitler' masaüstü widget'ını ekleyebilir, kilit ekranı ve bildirim çubuğunda sonraki vakte kalan süreyi canlı sayaçla anlık izleyebilirsiniz.
            </p>
            <div className="text-[11px] font-semibold text-blue-400/90 pt-1 flex items-center gap-1">
              <span>Android Widget & Canlı Geri Sayım</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 7 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <Palette className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Dijital Kütüphane & Sanal Müze
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Dahili PDF, EPUB ve DOCX okuyuculu zengin İslami ilim kütüphanesi, Kütüb-i Sitte hadis külliyatı ve mukaddes emanetlerin yer aldığı yüksek çözünürlüklü 3D sanal İslam müzesi.
            </p>
            <div className="text-[11px] font-semibold text-emerald-400/90 pt-1 flex items-center gap-1">
              <span>EPUB / PDF Okuyucu & Sanat Galerisi</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 8 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-violet-500/10 border border-violet-500/30 flex items-center justify-center text-violet-400">
              <Gamepad2 className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              9 Eğitici İslami Oyun & Bilgi Yarışı
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Arapça öğrenim oyunları, Sure Bulmaca, Kelime Tahmin, Dua ve Esma Eşleştirme, Abdest Sıralama, İslami Sudoku ve bilgi yarışmalarıyla hem öğrenin hem yarışın.
            </p>
            <div className="text-[11px] font-semibold text-violet-400/90 pt-1 flex items-center gap-1">
              <span>Eğitici Zeka Oyunları & Quiz</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 9 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              3 Kademeli Reklam Modu & İçerik Koruması
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Sunucu ve altyapı giderlerini karşılamak amacıyla Google AdMob ile desteklenir. Ayarlar menüsünden 'Az Reklam' (yalnızca alt banner), 'Dengeli' veya 'Tam Destek' modunu dilediğiniz gibi seçebilir veya kapatabilirsiniz. Kumar, alkol ve gayri ahlaki içerikler tavizsiz engellenir.
            </p>
            <div className="text-[11px] font-semibold text-amber-400/90 pt-1 flex items-center gap-1">
              <span>İslami Filtreli & Kullanıcı Kontrollü</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 10 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-center text-rose-400">
              <Calculator className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Ramazan İmsakiyesi & Zekat Hesaplayıcı
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              İftar ve sahur geri sayımı, Ramazan duaları, güncel nisap miktarına göre altın, gümüş ve nakit zekat hesaplama ile kaza namazı/orucu takip çizelgesi.
            </p>
            <div className="text-[11px] font-semibold text-rose-400/90 pt-1 flex items-center gap-1">
              <span>İbadet & Mali Rehberlik</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 11 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-indigo-500/10 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
              <MessageSquare className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Topluluk Etkinlikleri & Forum
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Fırat Üniversitesi Fikir Öğrenci Topluluğu seminerleri, konferansları, bültenleri ve İslami soru-cevap forumu ile daima diri bir kardeşlik bağı.
            </p>
            <div className="text-[11px] font-semibold text-indigo-400/90 pt-1 flex items-center gap-1">
              <span>Gençlik & İlim Faaliyetleri</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

          {/* Card 12 */}
          <div className="glass-panel glass-panel-hover rounded-2xl p-6 sm:p-7 space-y-4">
            <div className="w-12 h-12 rounded-xl bg-teal-500/10 border border-teal-500/30 flex items-center justify-center text-teal-400">
              <Cpu className="w-6 h-6" />
            </div>
            <h3 className="text-lg font-bold text-white tracking-tight">
              Yapay Zeka Destekli Seccade Tespiti
            </h3>
            <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
              Cihaz üzerinde yerel çalışan Fast-TFLite derin öğrenme modeli ile kamera üzerinden seccade tanıma ve kıble istikametini teknolojik olarak doğrulama.
            </p>
            <div className="text-[11px] font-semibold text-teal-400/90 pt-1 flex items-center gap-1">
              <span>Cihaz İçi Derin Öğrenme</span>
              <ArrowRight className="w-3 h-3" />
            </div>
          </div>

        </div>

      </section>

      {/* ==================== SPECS & METRIC SECTION ==================== */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        <div className="glass-panel rounded-3xl p-8 sm:p-12 border border-white/10">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-8 text-center divide-y md:divide-y-0 md:divide-x divide-white/[0.08]">
            <div className="pt-4 md:pt-0">
              <span className="text-3xl sm:text-4xl font-black text-white block">48+</span>
              <span className="text-xs font-semibold text-emerald-400 uppercase tracking-wider mt-1 block">Dil Seçeneği</span>
            </div>
            <div className="pt-4 md:pt-0">
              <span className="text-3xl sm:text-4xl font-black text-white block">3 Mod</span>
              <span className="text-xs font-semibold text-emerald-400 uppercase tracking-wider mt-1 block">Reklam Modu (veya Reklamsız)</span>
            </div>
            <div className="pt-4 md:pt-0">
              <span className="text-3xl sm:text-4xl font-black text-white block">9 Oyun</span>
              <span className="text-xs font-semibold text-emerald-400 uppercase tracking-wider mt-1 block">Eğitici Zeka & Bilgi Yarışı</span>
            </div>
            <div className="pt-4 md:pt-0">
              <span className="text-3xl sm:text-4xl font-black text-white block">%100</span>
              <span className="text-xs font-semibold text-emerald-400 uppercase tracking-wider mt-1 block">Ücretsiz Kamu Yararı</span>
            </div>
          </div>
        </div>
      </section>

      {/* ==================== DOWNLOAD CTA BANNER ==================== */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10 pb-8">
        <div className="relative rounded-3xl overflow-hidden p-8 sm:p-14 bg-gradient-to-r from-emerald-950/60 via-slate-900/80 to-teal-950/60 border border-emerald-500/30 shadow-[0_20px_50px_rgba(16,185,129,0.15)] text-center space-y-6">
          <div className="max-w-2xl mx-auto space-y-3">
            <div className="w-16 h-16 mx-auto rounded-2xl bg-gradient-to-br from-emerald-500/20 to-sky-500/10 border border-emerald-500/30 p-2 shadow-[0_0_30px_rgba(16,185,129,0.25)] flex items-center justify-center mb-3">
              <img src={fikirLogo} alt="Fikir Logo" className="w-full h-full object-contain" />
            </div>
            <h2 className="text-2xl sm:text-4xl font-black text-white tracking-tight">
              Kuran ve İlimle Dolu Bir Yolculuğa <br />
              Bugün Başlayın
            </h2>
            <p className="text-xs sm:text-sm text-slate-300">
              Google Play Store üzerinden hemen ücretsiz indirin, topluluğumuzun bir parçası olun.
            </p>
          </div>

          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-2">
            <a
              href={GOOGLE_PLAY_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2.5 px-7 py-4 rounded-xl text-sm font-bold text-white bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 border border-emerald-400/40 shadow-[0_0_25px_rgba(16,185,129,0.4)] transition-all transform active:scale-95"
            >
              <Download className="w-5 h-5 text-emerald-200" />
              <span>Google Play Store'da İndir</span>
            </a>

            <Link
              to="/privacy"
              className="inline-flex items-center gap-2 px-6 py-4 rounded-xl text-sm font-semibold text-slate-300 glass-pill hover:bg-white/[0.08] hover:text-white transition-all"
            >
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              <span>Gizlilik & İzin Politikaları</span>
            </Link>
          </div>

          <p className="text-[11px] text-slate-500 pt-2">
            Paket Kimliği: <code className="text-slate-400 font-mono">org.fikirogrencitoplulugu.app</code>
          </p>
        </div>
      </section>

    </div>
  );
};

export default Home;
