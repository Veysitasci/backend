import React from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, Heart, ExternalLink, Download, Sparkles } from 'lucide-react';
import fikirLogo from '../assets/Fikir_Logo.png';

const GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app";

const Footer: React.FC = () => {
  return (
    <footer className="mt-20 border-t border-white/[0.08] bg-[#02050c]/80 backdrop-blur-2xl">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 lg:py-16">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8 lg:gap-12">
          
          {/* Brand info */}
          <div className="space-y-4">
            <div className="flex items-center gap-3">
              <div className="flex items-center justify-center w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500/20 to-sky-500/10 border border-emerald-500/30 p-1 overflow-hidden shadow-[0_0_15px_rgba(16,185,129,0.15)]">
                <img src={fikirLogo} alt="Fikir Öğrenci Topluluğu Logo" className="w-full h-full object-contain" />
              </div>
              <div>
                <span className="text-base font-black text-white tracking-tight">FİKİR MOBİL</span>
                <p className="text-[10px] text-emerald-400 font-semibold tracking-wider uppercase">Fırat Üniversitesi</p>
              </div>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">
              Fırat Üniversitesi Fikir Öğrenci Topluluğu tarafından geliştirilen, 48 dilde Kuran-ı Kerim, Diyanet namaz vakitleri ve zikir halkalarını sunan resmi mobil uygulama.
            </p>
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg glass-pill text-[11px] text-slate-300">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
              <span>Şeffaf Reklam & İçerik Koruması</span>
            </div>
          </div>

          {/* Quick Links */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200 mb-4 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
              Mobil Uygulama
            </h4>
            <ul className="space-y-2.5 text-xs text-slate-400">
              <li>
                <Link to="/" className="hover:text-emerald-300 transition-colors">
                  Tanıtım & Özellikler (Vitrin)
                </Link>
              </li>
              <li>
                <a 
                  href={GOOGLE_PLAY_URL} 
                  target="_blank" 
                  rel="noopener noreferrer" 
                  className="hover:text-emerald-300 transition-colors inline-flex items-center gap-1"
                >
                  <Download className="w-3 h-3 text-emerald-400" />
                  Google Play Store'da Görüntüle
                </a>
              </li>
              <li>
                <Link to="/support" className="hover:text-emerald-300 transition-colors">
                  Teknik Destek ve Geri Bildirim
                </Link>
              </li>
              <li className="text-[11px] text-slate-500">
                Paket: <code className="text-emerald-400/90 font-mono">org.fikirogrencitoplulugu.app</code>
              </li>
            </ul>
          </div>

          {/* Legal Links (Play Store Compliant) */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200 mb-4">
              Google Play & Hukuki
            </h4>
            <ul className="space-y-2.5 text-xs text-slate-400">
              <li>
                <Link to="/privacy" className="hover:text-emerald-300 transition-colors">
                  Gizlilik Politikası (Privacy Policy)
                </Link>
              </li>
              <li>
                <Link to="/terms" className="hover:text-emerald-300 transition-colors">
                  Kullanım Koşulları (Terms of Service)
                </Link>
              </li>
              <li>
                <Link to="/delete-account" className="hover:text-emerald-300 transition-colors text-amber-300/80 hover:text-amber-300">
                  Hesap ve Veri Silme Talebi (Data Deletion)
                </Link>
              </li>
              <li>
                <Link to="/prominent-disclosure" className="hover:text-emerald-300 transition-colors">
                  İzin Aydınlatma ve Açık Rıza
                </Link>
              </li>
              <li>
                <a href="/app-ads.txt" target="_blank" className="hover:text-emerald-300 transition-colors">
                  app-ads.txt Doğrulaması
                </a>
              </li>
            </ul>
          </div>

          {/* Topluluk & Bağlantılar */}
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200 mb-4">
              Topluluk ve Ekosistem
            </h4>
            <ul className="space-y-2.5 text-xs text-slate-400">
              <li>
                <a 
                  href="https://fikirogrencitoplulugu.org.tr" 
                  target="_blank" 
                  rel="noopener noreferrer" 
                  className="hover:text-emerald-300 transition-colors inline-flex items-center gap-1"
                >
                  Resmi Topluluk Web Sitesi
                  <ExternalLink className="w-3 h-3 text-slate-500" />
                </a>
              </li>
              <li>
                <a 
                  href="https://api.fikirogrencitoplulugu.org.tr" 
                  target="_blank" 
                  rel="noopener noreferrer" 
                  className="hover:text-emerald-300 transition-colors inline-flex items-center gap-1"
                >
                  FİKİR Kuran API Geliştirici Portalı
                  <ExternalLink className="w-3 h-3 text-slate-500" />
                </a>
              </li>
              <li>
                <a 
                  href="https://github.com/Veysitasci" 
                  target="_blank" 
                  rel="noopener noreferrer" 
                  className="hover:text-emerald-300 transition-colors inline-flex items-center gap-1"
                >
                  Açık Kaynak Kod Deposu (GitHub)
                  <ExternalLink className="w-3 h-3 text-slate-500" />
                </a>
              </li>
              <li className="pt-2">
                <span className="text-[11px] text-slate-500">İletişim: toplulukfikir@gmail.com</span>
              </li>
            </ul>
          </div>

        </div>

        {/* Bottom bar */}
        <div className="mt-12 pt-6 border-t border-white/[0.06] flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
          <p>© {new Date().getFullYear()} Fırat Üniversitesi Fikir Öğrenci Topluluğu. Tüm hakları saklıdır.</p>
          <div className="flex items-center gap-3 text-[11px]">
            <span className="px-2 py-0.5 rounded glass-pill text-emerald-400">Google Play Uyumlu</span>
            <span className="px-2 py-0.5 rounded glass-pill text-sky-400">KVKK Uyumlu</span>
            <span className="flex items-center gap-1 text-slate-400">
              Sevgi ve ihlas ile inşa edildi <Heart className="w-3 h-3 text-rose-500 fill-rose-500" />
            </span>
          </div>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
