import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { 
  Shield, 
  FileText, 
  UserX, 
  HelpCircle, 
  Layers, 
  Menu, 
  X, 
  Sparkles,
  Download
} from 'lucide-react';
import fikirLogo from '../assets/Fikir_Logo.png';

const GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app";

const Navbar: React.FC = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const location = useLocation();

  // Close mobile menu on page change
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const navLinks = [
    { name: 'Vitrin', path: '/', icon: <Sparkles className="w-3.5 h-3.5" /> },
    { name: 'Gizlilik Politikası', path: '/privacy', icon: <Shield className="w-3.5 h-3.5" /> },
    { name: 'Kullanım Şartları', path: '/terms', icon: <FileText className="w-3.5 h-3.5" /> },
    { name: 'İzinler', path: '/prominent-disclosure', icon: <Layers className="w-3.5 h-3.5" /> },
    { name: 'Hesap Silme', path: '/delete-account', icon: <UserX className="w-3.5 h-3.5" /> },
    { name: 'Destek', path: '/support', icon: <HelpCircle className="w-3.5 h-3.5" /> },
  ];

  return (
    <header className="sticky top-0 z-50 px-4 sm:px-6 lg:px-8 pt-4 pb-2">
      <div className="max-w-7xl mx-auto">
        <nav className="glass-panel rounded-2xl px-4 sm:px-6 py-3.5 flex items-center justify-between transition-all duration-300">
          
          {/* Brand Logo */}
          <Link to="/" className="flex items-center gap-3 group select-none shrink-0">
            <div className="relative flex items-center justify-center w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500/20 to-sky-500/10 border border-emerald-500/30 shadow-[0_0_20px_rgba(16,185,129,0.2)] group-hover:border-emerald-400/50 group-hover:shadow-[0_0_25px_rgba(16,185,129,0.35)] transition-all duration-300 p-1 overflow-hidden">
              <img src={fikirLogo} alt="Fikir Öğrenci Topluluğu Logo" className="w-full h-full object-contain" />
              <div className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-emerald-400 animate-ping opacity-75" />
            </div>
            <div className="flex flex-col">
              <div className="flex items-center gap-1.5 leading-none">
                <span className="text-base sm:text-lg font-black tracking-tight text-white group-hover:text-emerald-300 transition-colors">
                  FİKİR
                </span>
                <span className="text-[10px] font-black px-1.5 py-0.5 rounded-md bg-emerald-500/15 text-emerald-400 border border-emerald-500/30 tracking-wider">
                  MOBİL
                </span>
              </div>
              <span className="text-[9px] font-bold tracking-[0.16em] text-slate-400 uppercase leading-none mt-1 group-hover:text-emerald-400/80 transition-colors">
                ÖĞRENCİ TOPLULUĞU
              </span>
            </div>
          </Link>

          {/* Desktop Navigation Links */}
          <div className="hidden lg:flex items-center gap-1 xl:gap-2">
            {navLinks.map((link) => {
              const isActive = location.pathname === link.path;
              return (
                <Link
                  key={link.path}
                  to={link.path}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold transition-all duration-200 ${
                    isActive
                      ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 shadow-[0_0_15px_rgba(16,185,129,0.15)]'
                      : 'text-slate-300 hover:text-white hover:bg-white/[0.05]'
                  }`}
                >
                  <span className={isActive ? 'text-emerald-400' : 'text-slate-400'}>
                    {link.icon}
                  </span>
                  <span>{link.name}</span>
                </Link>
              );
            })}
          </div>

          {/* Google Play CTA Button */}
          <div className="hidden sm:flex items-center gap-3 shrink-0">
            <a
              href={GOOGLE_PLAY_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="group relative inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold tracking-wide text-white bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 border border-emerald-400/30 shadow-[0_0_20px_rgba(16,185,129,0.3)] hover:shadow-[0_0_28px_rgba(16,185,129,0.5)] transition-all duration-300 transform active:scale-95"
            >
              <Download className="w-3.5 h-3.5 text-emerald-200 group-hover:animate-bounce" />
              <span>Google Play'den İndir</span>
            </a>
          </div>

          {/* Mobile Menu Toggle */}
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="lg:hidden p-2 rounded-xl glass-pill text-slate-300 hover:text-white transition-colors"
            aria-label="Menüyü Aç/Kapat"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </nav>

        {/* Mobile Dropdown Menu */}
        {mobileMenuOpen && (
          <div className="lg:hidden mt-2 glass-panel rounded-2xl p-4 space-y-2 border border-white/10 shadow-2xl animate-in fade-in slide-in-from-top-2 duration-200">
            <div className="grid grid-cols-1 gap-1">
              {navLinks.map((link) => {
                const isActive = location.pathname === link.path;
                return (
                  <Link
                    key={link.path}
                    to={link.path}
                    className={`flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                      isActive
                        ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/30'
                        : 'text-slate-300 hover:bg-white/[0.04] hover:text-white'
                    }`}
                  >
                    <span className={isActive ? 'text-emerald-400' : 'text-slate-400'}>
                      {link.icon}
                    </span>
                    <span>{link.name}</span>
                  </Link>
                );
              })}
            </div>

            <div className="pt-3 border-t border-white/[0.08]">
              <a
                href={GOOGLE_PLAY_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="w-full flex items-center justify-center gap-2 px-4 py-3 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-emerald-600 to-teal-600 shadow-[0_0_20px_rgba(16,185,129,0.3)] text-center"
              >
                <Download className="w-4 h-4" />
                <span>Google Play'den İndir (Play Store)</span>
              </a>
            </div>
          </div>
        )}
      </div>
    </header>
  );
};

export default Navbar;
