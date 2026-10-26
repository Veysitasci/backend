import React from 'react';
import { Link } from 'react-router-dom';
import { Layers, ArrowLeft, MapPin, Bell, Headphones, Power, ShieldCheck, Camera, Mic, Calendar, Image as ImageIcon } from 'lucide-react';

const ProminentDisclosure: React.FC = () => {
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
            <Layers className="w-3.5 h-3.5" />
            <span>Google Play İzin Şeffaflığı</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            İzin Aydınlatma ve Açık Rıza (Prominent Disclosure)
          </h1>
          <p className="text-xs sm:text-sm text-slate-400">
            FİKİR Mobil Uygulamasının İstediği İzinler ve Kullanım Amaçları
          </p>
        </div>
      </div>

      {/* Permissions Breakdown Cards */}
      <div className="space-y-6">
        
        {/* Permission 1: Location */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-emerald-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <MapPin className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">1. Hassas ve Yaklaşık Konum İzni</h2>
              <code className="text-[11px] text-emerald-400/90 font-mono">ACCESS_FINE_LOCATION & ACCESS_COARSE_LOCATION</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Namaz vakitleri coğrafi enlem ve boylamınıza göre hesaplanır. 
            Ayrıca kıble pusulası, bulunduğunuz konumdan Mekke-i Mükerreme'deki Kabe koordinatlarına doğru çizilen açıyı belirlemek için konumunuza ihtiyaç duyar.
          </p>
          <div className="p-3 rounded-xl bg-emerald-500/10 text-[11px] text-emerald-200">
            ✓ <strong>Gizlilik Garantisi:</strong> Konum veriniz sunucularımıza kaydedilmez, profilinizle eşleştirilmez, reklam ağlarıyla asla paylaşılmaz ve reklam hedeflemesinde kullanılmaz. Hesaplama cihazınız üzerinde yerel olarak yapılır.
          </div>
        </div>

        {/* Permission 2: Notifications */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-sky-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-sky-400">
              <Bell className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">2. Bildirim İzni</h2>
              <code className="text-[11px] text-sky-400/90 font-mono">POST_NOTIFICATIONS (Android 13+)</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Ezan vakitlerinde, vakit öncesi hatırlatıcılarda ve hatim halkası cüz paylaşımlarında 
            size sesli veya titreşimli bildirim gönderebilmek için istenir.
          </p>
          <div className="p-3 rounded-xl bg-sky-500/10 text-[11px] text-sky-200">
            ✓ Bildirim türlerini (örneğin sadece Sabah ezanı veya sessiz hatırlatma) uygulama içinden istediğiniz zaman özelleştirebilirsiniz.
          </div>
        </div>

        {/* Permission 3: Media & Background Playback */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-purple-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-purple-500/10 border border-purple-500/30 flex items-center justify-center text-purple-400">
              <Headphones className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">3. Arka Planda Ses Çalma İzni</h2>
              <code className="text-[11px] text-purple-400/90 font-mono">FOREGROUND_SERVICE_MEDIA_PLAYBACK</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Kuran-ı Kerim tilavetlerini, meal okumalarını veya duaları dinlerken 
            ekranı kilitlediğinizde veya başka bir uygulamaya geçtiğinizde sesin kesilmeden devam etmesini sağlar.
          </p>
        </div>

        {/* Permission 4: Wake Lock */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-amber-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <Power className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">4. Alarm ve Cihaz Uyandırma</h2>
              <code className="text-[11px] text-amber-400/90 font-mono">SCHEDULE_EXACT_ALARM / WAKE_LOCK</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Android'in pil tasarrufu modu sebebiyle ezan alarmının gecikmesini engellemek 
            ve tam vaktinde ezan okumasını tetiklemek amacıyla kullanılır.
          </p>
        </div>

        {/* Permission 5: Camera */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-teal-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-teal-500/10 border border-teal-500/30 flex items-center justify-center text-teal-400">
              <Camera className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">5. Kamera İzni</h2>
              <code className="text-[11px] text-teal-400/90 font-mono">CAMERA</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Seccade doğrulaması, profil fotoğrafı çekme ve etkinlik karekodlarını (QR) tarayarak giriş yapabilmek için kullanılır. Asla izniniz olmadan veya arka planda kamera çalıştırılmaz.
          </p>
        </div>

        {/* Permission 6: Microphone */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-rose-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-rose-500/10 border border-rose-500/30 flex items-center justify-center text-rose-400">
              <Mic className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">6. Mikrofon İzni</h2>
              <code className="text-[11px] text-rose-400/90 font-mono">RECORD_AUDIO</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Not defterinde sesli not kaydetmek ve sesli arama yapabilmek için kullanılır. Yalnızca kullanıcı mikrofon simgesine tıkladığında kayıt yapılır.
          </p>
        </div>

        {/* Permission 7: Calendar */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-indigo-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-indigo-500/10 border border-indigo-500/30 flex items-center justify-center text-indigo-400">
              <Calendar className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">7. Takvim İzni</h2>
              <code className="text-[11px] text-indigo-400/90 font-mono">READ_CALENDAR / WRITE_CALENDAR</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Dini günleri, kandil gecelerini ve topluluk etkinliklerini cihaz takviminize hatırlatıcı olarak ekleyebilmeniz için kullanılır.
          </p>
        </div>

        {/* Permission 8: Media Storage */}
        <div className="glass-panel rounded-3xl p-6 sm:p-8 space-y-3 border border-cyan-500/20">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-cyan-500/10 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
              <ImageIcon className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">8. Fotoğraf ve Medya Galerisi</h2>
              <code className="text-[11px] text-cyan-400/90 font-mono">READ / WRITE_EXTERNAL_STORAGE</code>
            </div>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed pl-13">
            <strong>Neden İstenir:</strong> Etkinlik afişlerini, namaz vakti kartlarını ve ayet görsellerini galerinize kaydedebilmeniz ve geri bildirim formuna ekran görüntüsü ekleyebilmeniz için kullanılır.
          </p>
        </div>

      </div>

      {/* Assurance Box */}
      <div className="p-6 rounded-3xl glass-panel border border-white/10 text-center space-y-3">
        <ShieldCheck className="w-8 h-8 text-emerald-400 mx-auto" />
        <h3 className="text-base font-bold text-white">Gizliliğiniz Bizim Emanetimizdir</h3>
        <p className="text-xs text-slate-400 max-w-xl mx-auto leading-relaxed">
          FİKİR Mobil, sadece ibadetlerinizi ve ilmi çalışmalarınızı kolaylaştırmak için gerekli olan minimum izinleri talep eder. 
          Hiçbir izin kötüye kullanılmaz veya gereksiz yere talep edilmez.
        </p>
      </div>

    </div>
  );
};

export default ProminentDisclosure;
