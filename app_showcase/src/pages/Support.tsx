import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { HelpCircle, ArrowLeft, Mail, MessageSquare, ChevronDown } from 'lucide-react';

const Support: React.FC = () => {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const faqs = [
    {
      q: "Uygulamada reklam var mı? Reklamları kapatabilir miyim?",
      a: "Evet, uygulamada sunucu, API altyapısı ve geliştirme giderlerini desteklemek amacıyla Google AdMob reklamları yer alır; ancak kontrol tamamen sizdedir. Profil > Ayarlar > Reklam Ayarları menüsünden 'Reklamları Göster' anahtarını kapatarak reklamları dilediğiniz zaman tamamen devre dışı bırakıp uygulamayı %100 reklamsız kullanabilirsiniz. Reklamları açık tuttuğunuzda ise 'Az Reklam' (yalnızca sayfa altı banner), 'Dengeli' (banner + liste arası sade kartlar) veya 'Tam Destek' modlarından dilediğinizi seçebilirsiniz. Kumar, alkol, flört, tütün ve gayri ahlaki içerikler katı İslami filtreleme ile tüm modlarda zorunlu olarak engellenir."
    },
    {
      q: "Reklam modları (Az Reklam, Dengeli, Tam Destek) arasındaki farklar nelerdir?",
      a: "• Az Reklam (Minimal): Yalnızca ekranın alt kısmında küçük ve dikkat dağıtmayan bir banner gösterilir; tam ekran veya liste arası reklam çıkmaz.\n• Dengeli (Balanced): Sayfa altı banner'a ek olarak listeler ve içerik geçişleri arasına göze batmayan sade reklam kartları yerleştirilir.\n• Tam Destek (Full): Sayfa geçişlerinde belirli aralıklarla çıkan interstitial (geçiş) ve gönüllü ödüllü reklamlarla öğrenci topluluğumuza ve sunucu giderlerimize en yüksek desteği sağlar."
    },
    {
      q: "Namaz vakitleri hangi kaynaktan alınıyor ve nasıl hesaplanıyor?",
      a: "Namaz vakitleri T.C. Diyanet İşleri Başkanlığı'nın astronomik hesaplama algoritmalarıyla bulunduğunuz GPS enlem ve boylam koordinatlarına göre milisaniyelik hassasiyetle hesaplanır. Şehir veya ilçe değiştirdiğinizde konumunuza göre vakitler otomatik senkronize edilir. Dilerseniz il/ilçe arama kutusundan manuel seçim de yapabilirsiniz."
    },
    {
      q: "Kıble pusulası neden farklı yönü gösterebilir ve nasıl kalibre edilir?",
      a: "Kıble pusulası telefonunuzun manyetik sensörünü (pusula donanımını) ve GPS koordinatlarını kullanarak Kabe-i Muazzama'nın açısını belirler. Telefon kılıfındaki mıknatıslar, metal yüzeyler veya yakındaki elektrikli cihazlar manyetik alanı etkileyebilir. Pusulayı kullanmadan önce cihazınızı havada '8' çizecek şekilde kalibre etmeniz önerilir."
    },
    {
      q: "Kuran sesleri ve mealleri internetsiz (çevrimdışı) kullanılabilir mi?",
      a: "Evet. 48 dildeki Kuran-ı Kerim metin ve mealleri uygulamanın yerel veritabanında saklanır ve internetsiz okunabilir. Dinlemek istediğiniz sure veya cüz kıraatlerini bir kez cihazınıza indirdiğinizde çevrimdışı (offline) modda yüksek ses kalitesiyle kesintisiz dinleyebilirsiniz."
    },
    {
      q: "Android Ana Ekran Widget'ı ve Kilit Ekranı Canlı Sayacı nasıl kullanılır?",
      a: "Android ana ekranınıza 'FİKİR Vakitler' (140x70dp) masaüstü widget'ını ekleyerek günün vakitlerini ve sıradaki vakte kalan süreyi uygulamayı açmadan görebilirsiniz. Ayrıca bildirim çubuğunda ve kilit ekranında bir sonraki namaza kalan süreyi saniye saniye gösteren canlı geri sayım sayacı aktiftir."
    },
    {
      q: "Dahili Kütüphane hangi dosya formatlarını destekler?",
      a: "Uygulamamız harici bir okuyucuya ihtiyaç duymadan PDF, EPUB ve DOCX formatındaki kitap ve risaleleri doğrudan kendi içinde açabilen gelişmiş bir okuyucuya sahiptir. Gece modu, yazı boyutu ayarlama, sayfa kaldığı yeri hatırlama ve yer imi özellikleri mevcuttur."
    },
    {
      q: "Uygulama içinde hangi eğitici İslami oyunlar yer alıyor?",
      a: "FİKİR Mobil bünyesinde 9 farklı eğitici zeka ve bilgi oyunu bulunur: 1) Arapça Harf ve Kelime Yarışı, 2) Kuran Yarışı, 3) Sure Bulmaca, 4) Kelime Tahmin, 5) Dua Eşleştirme, 6) Esmaü'l Hüsna Eşleştirme, 7) Abdest Sıralama, 8) İslami Sudoku, 9) 3D Hafıza Oyunu ve kapsamlı İslami Bilgi Yarışması (Quiz)."
    },
    {
      q: "Kaza namazı, oruç ve zekat hesaplama modülleri var mı?",
      a: "Evet. Kaza Namazı ve Oruç takip modülüyle kılınmamış namazlarınızı ve kaza oruçlarınızı kaydedebilir, artırıp azaltabilirsiniz. Zekat Hesaplayıcı modülü ile altın, gümüş, nakit para ve ticaret mallarınızı güncel nisap miktarına göre hesaplayabilirsiniz. Ayrıca Ramazan ayı için özel İmsakiye, iftar/sahur sayacı ve günlük iftar duaları da mevcuttur."
    },
    {
      q: "Topluluk hatim halkalarına nasıl katılabilirim? Üyelik zorunlu mu?",
      a: "Uygulamanın temel özellikleri (vakitler, pusula, Kuran, zikirmatik, oyunlar) için üyelik zorunlu değildir. Hatim bölümünden aktif hatim halkalarını görebilir, boş cüzlerden dilediğinizi alarak dahil olabilirsiniz. Cüzünüzü bitirdiğinizde 'Tamamlandı' olarak işaretleyebilirsiniz. Hatim takibi ve aygıtlar arası senkronizasyon için ücretsiz hesap açmanız yeterlidir."
    },
    {
      q: "Uygulama hangi Android sürümlerini destekler?",
      a: "FİKİR Mobil, Android 8.0 (Oreo / API 26) ve üzerindeki tüm Android telefon ve tabletlerle tam uyumludur. Android 14, 15 ve 16 sürümleri için en güncel sistem mimarileri (64-bit ve 32-bit: armeabi-v7a, arm64-v8a) optimize edilmiştir."
    },
    {
      q: "Hesabımı ve verilerimi nasıl silebilirim?",
      a: "Uygulama içerisinden Profil > Ayarlar > Hesabımı Sil adımıyla anında veya web sitemizdeki 'Hesap Silme Talebi' sayfasından e-posta adresinizi girerek tüm kişisel verilerinizi kalıcı olarak silebilirsiniz."
    }
  ];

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
            <HelpCircle className="w-3.5 h-3.5" />
            <span>Yardım & Destek Merkezi</span>
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
            Destek ve Sıkça Sorulan Sorular
          </h1>
          <p className="text-xs sm:text-sm text-slate-400">
            FİKİR Mobil ile ilgili her türlü soru, hata bildirimi ve öneriniz için buradayız.
          </p>
        </div>
      </div>

      {/* Contact Channels */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div className="glass-panel rounded-2xl p-6 space-y-3 border border-emerald-500/20">
          <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
            <Mail className="w-5 h-5" />
          </div>
          <h3 className="text-sm font-bold text-white">E-posta ile İletişim</h3>
          <p className="text-xs text-slate-400">Tüm teknik destek talepleri ve geri bildirimler için:</p>
          <div className="space-y-1">
            <a 
              href="mailto:toplulukfikir@gmail.com" 
              className="text-xs font-mono text-emerald-400 hover:underline block"
            >
              toplulukfikir@gmail.com
            </a>
            <a 
              href="mailto:destek@fikirogrencitoplulugu.org.tr" 
              className="text-xs font-mono text-slate-400 hover:underline block"
            >
              destek@fikirogrencitoplulugu.org.tr
            </a>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-6 space-y-3 border border-sky-500/20">
          <div className="w-10 h-10 rounded-xl bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-sky-400">
            <MessageSquare className="w-5 h-5" />
          </div>
          <h3 className="text-sm font-bold text-white">Topluluk ve Katkı</h3>
          <p className="text-xs text-slate-400">Fikir Öğrenci Topluluğu resmi kanalları:</p>
          <div className="space-y-1">
            <a 
              href="https://fikirogrencitoplulugu.org.tr" 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-xs text-sky-400 hover:underline block"
            >
              fikirogrencitoplulugu.org.tr
            </a>
            <a 
              href="https://github.com/Veysitasci" 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-xs text-slate-400 hover:underline block"
            >
              github.com/Veysitasci
            </a>
          </div>
        </div>
      </div>

      {/* FAQ Accordion */}
      <div className="glass-panel rounded-3xl p-6 sm:p-10 space-y-4 border border-white/10">
        <h2 className="text-lg font-bold text-white mb-6">Sıkça Sorulan Sorular</h2>
        
        <div className="space-y-3">
          {faqs.map((faq, idx) => {
            const isOpen = openFaq === idx;
            return (
              <div 
                key={idx}
                className="rounded-2xl border border-white/[0.08] bg-white/[0.02] overflow-hidden transition-all"
              >
                <button
                  onClick={() => setOpenFaq(isOpen ? null : idx)}
                  className="w-full p-4 sm:p-5 flex items-center justify-between text-left text-sm font-semibold text-white hover:text-emerald-300 transition-colors"
                >
                  <span>{faq.q}</span>
                  <ChevronDown className={`w-4 h-4 text-slate-400 shrink-0 transition-transform duration-200 ${isOpen ? 'rotate-180 text-emerald-400' : ''}`} />
                </button>
                {isOpen && (
                  <div className="px-4 pb-4 sm:px-5 sm:pb-5 text-xs text-slate-300 leading-relaxed border-t border-white/[0.04] pt-3">
                    {faq.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

    </div>
  );
};

export default Support;
