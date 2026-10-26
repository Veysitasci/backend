import React, { useState, useEffect } from 'react';
import { 
  MapPin, 
  Search, 
  Compass, 
  Download, 
  CheckCircle2,
  ChevronRight
} from 'lucide-react';
import { 
  TURKEY_PROVINCES, 
  type Province, 
  fetchPrayerTimes, 
  calculateVakitState, 
  type ActiveVakitState,
  getSavedProvince,
  saveSelectedProvince
} from '../services/prayerService';

const GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app";

export const GooglePrayerTimesWidget: React.FC = () => {
  const [selectedProvince, setSelectedProvince] = useState<Province>(() => {
    return getSavedProvince();
  });
  const [searchQuery, setSearchQuery] = useState('');
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [prayerData, setPrayerData] = useState<any>(null);
  const [vakitState, setVakitState] = useState<ActiveVakitState | null>(null);
  const [, setIsLoading] = useState(true);

  // Sync with other components when city changes in storage
  useEffect(() => {
    const handleCityChanged = (e: Event) => {
      const customEvent = e as CustomEvent<Province>;
      if (customEvent.detail && customEvent.detail.id !== selectedProvince.id) {
        setSelectedProvince(customEvent.detail);
      }
    };
    window.addEventListener('fikir_city_changed', handleCityChanged);
    return () => window.removeEventListener('fikir_city_changed', handleCityChanged);
  }, [selectedProvince.id]);

  // Fetch prayer times on province change
  useEffect(() => {
    let isMounted = true;
    setIsLoading(true);

    fetchPrayerTimes(selectedProvince.slug).then((data) => {
      if (!isMounted) return;
      setPrayerData(data.times);
      setVakitState(calculateVakitState(data.times, new Date()));
      setIsLoading(false);
    }).catch(() => {
      if (isMounted) setIsLoading(false);
    });

    return () => { isMounted = false; };
  }, [selectedProvince]);


  // 1-second live countdown ticker
  useEffect(() => {
    if (!prayerData) return;
    const interval = setInterval(() => {
      setVakitState(calculateVakitState(prayerData, new Date()));
    }, 1000);
    return () => clearInterval(interval);
  }, [prayerData]);

  const filteredProvinces = TURKEY_PROVINCES.filter(p => 
    p.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div id="namaz-vakitleri" className="relative w-full max-w-5xl mx-auto">
      
      {/* Background ambient lighting */}
      <div className="absolute -inset-1 bg-gradient-to-r from-emerald-500/20 via-teal-500/10 to-sky-500/20 rounded-3xl blur-2xl opacity-50 pointer-events-none" />

      {/* Main Container: Google Search OneBox Style Widget */}
      <div className="relative rounded-3xl bg-slate-900/80 border border-emerald-500/20 backdrop-blur-xl shadow-2xl p-6 sm:p-8 overflow-hidden">
        
        {/* Top Header Row */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-white/10">
          
          {/* City & Search Title */}
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-ping" />
                Canlı Diyanet Senkronu
              </span>
              <span className="text-xs text-slate-400 font-mono hidden sm:inline">
                {vakitState?.hijriDateStr || "Hicri Takvim"}
              </span>
            </div>

            <div className="flex items-baseline gap-2 pt-1">
              <h2 className="text-2xl sm:text-3xl font-black text-white tracking-tight flex items-center gap-2">
                <MapPin className="w-6 h-6 text-emerald-400 shrink-0" />
                <span>{selectedProvince.name} Namaz Vakitleri</span>
              </h2>
              <span className="text-xs text-slate-400 hidden lg:inline">
                ({vakitState?.gregorianDateStr || "Bugün"})
              </span>
            </div>
          </div>

          {/* Quick Province Selector / Search */}
          <div className="relative w-full md:w-72">
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                type="text"
                value={searchQuery}
                placeholder="İl/İlçe değiştir (örn: İstanbul, Alanya, Kadıköy)..."
                onFocus={() => setIsSearchOpen(true)}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setIsSearchOpen(true);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && searchQuery.trim()) {
                    const matched = filteredProvinces[0];
                    if (matched && matched.name.toLowerCase() === searchQuery.trim().toLowerCase()) {
                      setSelectedProvince(matched);
                      saveSelectedProvince(matched);
                    } else {
                      const custom: Province = matched || {
                        id: 999,
                        name: searchQuery.trim(),
                        slug: searchQuery.trim().toLowerCase().replace(/[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]/g, '-'),
                        qiblaAngle: 160,
                        qiblaDirection: 'Güneydoğu'
                      };
                      setSelectedProvince(custom);
                      saveSelectedProvince(custom);
                    }
                    setIsSearchOpen(false);
                    setSearchQuery('');
                  }
                }}
                className="w-full pl-9 pr-4 py-2.5 rounded-xl bg-slate-800/80 border border-white/10 text-xs sm:text-sm text-white placeholder-slate-400 focus:outline-none focus:border-emerald-500/50 transition-all"
              />
            </div>

            {/* Dropdown search results */}
            {isSearchOpen && (
              <div 
                className="absolute left-0 right-0 top-12 z-50 max-h-60 overflow-y-auto bg-slate-900 border border-emerald-500/30 rounded-xl shadow-2xl p-1 backdrop-blur-2xl animate-fade-in"
                onMouseLeave={() => setIsSearchOpen(false)}
              >
                <div className="text-[11px] font-semibold text-slate-400 px-3 py-1.5 border-b border-white/5">
                  İl veya İlçe Seçin ({filteredProvinces.length} sonuç)
                </div>
                <div className="space-y-0.5 mt-1">
                  {searchQuery.trim() && !TURKEY_PROVINCES.some(p => p.name.toLowerCase() === searchQuery.trim().toLowerCase()) && (
                    <button
                      type="button"
                      onClick={() => {
                        const custom: Province = {
                          id: 999,
                          name: searchQuery.trim(),
                          slug: searchQuery.trim().toLowerCase().replace(/[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]/g, '-'),
                          qiblaAngle: 160,
                          qiblaDirection: 'Güneydoğu'
                        };
                        setSelectedProvince(custom);
                        saveSelectedProvince(custom);
                        setIsSearchOpen(false);
                        setSearchQuery('');
                      }}
                      className="w-full text-left px-3 py-2 rounded-lg text-xs bg-emerald-500/20 text-emerald-300 font-bold hover:bg-emerald-500/30 mb-1 flex items-center justify-between"
                    >
                      <span>"{searchQuery.trim()}" Şehrini/İlçesini Kaydet</span>
                      <span className="text-[10px] text-emerald-400 font-mono">Özel Konum</span>
                    </button>
                  )}
                  {filteredProvinces.slice(0, 20).map((prov) => (
                    <button
                      key={prov.id}
                      type="button"
                      onClick={() => {
                        setSelectedProvince(prov);
                        saveSelectedProvince(prov);
                        setIsSearchOpen(false);
                        setSearchQuery('');
                      }}
                      className={`w-full text-left px-3 py-2 rounded-lg text-xs flex items-center justify-between transition-colors ${
                        selectedProvince.id === prov.id
                          ? 'bg-emerald-500/20 text-emerald-300 font-bold'
                          : 'text-slate-300 hover:bg-white/5 hover:text-white'
                      }`}
                    >
                      <span className="flex items-center gap-2">
                        <span className="w-5 text-[10px] text-slate-500 font-mono">{prov.id.toString().padStart(2, '0')}</span>
                        {prov.name}
                      </span>
                      <span className="text-[10px] text-slate-400">
                        Kıble: {prov.qiblaAngle}°
                      </span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>

        </div>

        {/* Current Active Prayer Focus Banner */}
        <div className="py-6 grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
          
          {/* Left Focus: Active Vakit & Live Countdown */}
          <div className="md:col-span-7 space-y-3">
            <div className="flex items-center gap-3">
              <span className="px-3 py-1 rounded-lg text-xs font-bold uppercase tracking-wider bg-emerald-500/20 text-emerald-300 border border-emerald-500/40">
                Şu Anki Vakit
              </span>
              <span className="text-xl font-bold text-white">
                {vakitState?.currentVakit?.label || "İkindi"} Vakti
              </span>
            </div>

            <div className="flex items-baseline gap-4">
              <span className="text-5xl sm:text-6xl font-black text-white tracking-tight font-mono">
                {vakitState?.currentVakit?.time || "15:24"}
              </span>
              <div>
                <span className="text-sm sm:text-base font-semibold text-slate-300 block">
                  {vakitState?.nextVakit?.label || "Akşam"} Vaktine Kalan:
                </span>
                <span className="text-lg sm:text-xl font-bold font-mono text-emerald-400 tracking-wide">
                  {vakitState?.timeRemainingStr || "-01:32:45"}
                </span>
              </div>
            </div>

            {/* Live Progress bar */}
            <div className="space-y-1.5 pt-1">
              <div className="flex justify-between text-xs text-slate-400 font-mono">
                <span>{vakitState?.currentVakit?.label}: {vakitState?.currentVakit?.time}</span>
                <span className="text-emerald-400 font-semibold">{vakitState?.timeRemainingHuman}</span>
                <span>{vakitState?.nextVakit?.label}: {vakitState?.nextVakit?.time}</span>
              </div>
              <div className="w-full h-2.5 bg-white/5 rounded-full overflow-hidden border border-white/5">
                <div 
                  className="h-full bg-gradient-to-r from-emerald-500 via-teal-400 to-sky-400 rounded-full shadow-[0_0_12px_rgba(16,185,129,0.8)] transition-all duration-1000 ease-linear"
                  style={{ width: `${vakitState?.progressPercent || 60}%` }}
                />
              </div>
            </div>
          </div>

          {/* Right Info: Qibla & Mobile App Download Info */}
          <div className="md:col-span-5 bg-white/[0.02] border border-white/5 rounded-2xl p-4 sm:p-5 flex flex-col justify-between gap-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-sky-500/10 border border-sky-500/30 flex items-center justify-center text-sky-400">
                  <Compass className="w-5 h-5 animate-spin-slow" />
                </div>
                <div>
                  <span className="text-xs text-slate-400 block">Kıble Açısı ({selectedProvince.name})</span>
                  <span className="text-sm font-bold text-white">
                    {selectedProvince.qiblaAngle}° {selectedProvince.qiblaDirection}
                  </span>
                </div>
              </div>

              <div className="text-right">
                <span className="text-xs text-slate-400 block">Hicri Gün</span>
                <span className="text-xs font-semibold text-emerald-300 font-mono">
                  {vakitState?.hijriDateStr.split(' ')[0]} {vakitState?.hijriDateStr.split(' ')[1]}
                </span>
              </div>
            </div>

            <a
              href={GOOGLE_PLAY_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="w-full py-2.5 px-4 rounded-xl bg-gradient-to-r from-emerald-600 via-emerald-500 to-teal-600 hover:from-emerald-500 hover:to-teal-500 border border-emerald-400/30 text-white text-xs font-bold flex items-center justify-center gap-2 transition-all shadow-[0_0_20px_rgba(16,185,129,0.25)]"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Ezan Vakti Bildirimleri İçin İndir</span>
              <ChevronRight className="w-3.5 h-3.5 ml-auto text-emerald-200" />
            </a>
          </div>

        </div>

        {/* ================= GOOGLE 6-VAKİT HORIZONTAL GRID ================= */}
        <div className="pt-6 border-t border-white/10 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {vakitState?.allVakits.map((vakit) => {
            const isCurrent = vakit.isCurrent;
            return (
              <div
                key={vakit.key}
                className={`relative rounded-2xl p-4 text-center transition-all ${
                  isCurrent
                    ? 'bg-gradient-to-b from-emerald-500/20 to-emerald-950/40 border-2 border-emerald-400/80 shadow-[0_0_25px_rgba(16,185,129,0.35)] scale-[1.03] z-10'
                    : 'bg-white/[0.02] border border-white/5 hover:border-white/15 hover:bg-white/[0.04]'
                }`}
              >
                {isCurrent && (
                  <span className="absolute -top-2.5 left-1/2 -translate-x-1/2 px-2 py-0.5 rounded-full text-[9px] font-extrabold uppercase tracking-wider bg-emerald-400 text-slate-950 shadow-md">
                    Şu Anda
                  </span>
                )}

                <span className={`text-xs block font-bold mb-1 ${
                  isCurrent ? 'text-emerald-300' : 'text-slate-400'
                }`}>
                  {vakit.label}
                </span>

                <span className={`text-2xl font-black block font-mono tracking-tight ${
                  isCurrent ? 'text-white' : 'text-slate-200'
                }`}>
                  {vakit.time}
                </span>

                <span className={`text-[10px] block mt-1 font-medium ${
                  isCurrent ? 'text-emerald-400/90' : 'text-slate-500'
                }`}>
                  {isCurrent 
                    ? `${vakitState?.timeRemainingHuman}`
                    : vakit.isNext 
                      ? 'Sıradaki Vakit'
                      : 'Diyanet Vakti'
                  }
                </span>
              </div>
            );
          })}
        </div>

        {/* Footer info note */}
        <div className="mt-6 pt-4 border-t border-white/5 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-400 gap-2">
          <div className="flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
            <span>Namaz vakitleri Diyanet İşleri Başkanlığı takvim verileriyle eşzamanlıdır.</span>
          </div>
          <span className="text-[11px] text-slate-500">
            Fırat Üniversitesi FİKİR Öğrenci Topluluğu İlim ve Teknoloji Portalı
          </span>
        </div>

      </div>

    </div>
  );
};
