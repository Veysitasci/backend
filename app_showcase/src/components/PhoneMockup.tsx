import React, { useState, useEffect } from 'react';
import { 
  BookOpen, 
  Compass, 
  Download, 
  MapPin, 
  RotateCw, 
  Check, 
  ChevronDown,
  Scroll,
  Sparkles
} from 'lucide-react';
import { 
  TURKEY_PROVINCES, 
  type Province, 
  fetchPrayerTimes, 
  calculateVakitState, 
  type ActiveVakitState,
  CURATED_VERSES,
  CURATED_HADITHS,
  CURATED_QUOTES,
  type QuranVerse,
  type HadithItem,
  type WisdomQuote,
  getSavedProvince,
  saveSelectedProvince,
  fetchDailyDashboard,
  fetchRandomAyah,
  fetchRandomHadith,
  fetchRandomWisdom
} from '../services/prayerService';

const GOOGLE_PLAY_URL = "https://play.google.com/store/apps/details?id=org.fikirogrencitoplulugu.app";

const TASBIH_PHRASES = [
  { text: 'Sübhanallah', max: 33 },
  { text: 'Elhamdülillah', max: 33 },
  { text: 'Allahu Ekber', max: 33 },
  { text: 'Lâ ilâhe illallâh', max: 99 },
];

type ContentTab = 'ayah' | 'hadith' | 'wisdom';

export const PhoneMockup: React.FC = () => {
  // Selected Province from persisted storage (localStorage)
  const [selectedProvince, setSelectedProvince] = useState<Province>(() => {
    return getSavedProvince();
  });
  const [isCityDropdownOpen, setIsCityDropdownOpen] = useState(false);
  const [citySearch, setCitySearch] = useState('');

  // Prayer times state
  const [prayerData, setPrayerData] = useState<any>(null);
  const [vakitState, setVakitState] = useState<ActiveVakitState | null>(null);
  const [isLoadingTimes, setIsLoadingTimes] = useState(true);

  // Dynamic Content Tab & Data State (Ayet / Hadis / Söz)
  const [activeTab, setActiveTab] = useState<ContentTab>('ayah');
  const [verse, setVerse] = useState<QuranVerse>(CURATED_VERSES[0]);
  const [hadith, setHadith] = useState<HadithItem>(CURATED_HADITHS[0]);
  const [wisdom, setWisdom] = useState<WisdomQuote>(CURATED_QUOTES[0]);
  const [isLoadingContent, setIsLoadingContent] = useState(false);

  // Tasbih state
  const [tasbihCount, setTasbihCount] = useState(33);
  const [tasbihPhraseIdx, setTasbihPhraseIdx] = useState(0);
  const [isTasbihPulsing, setIsTasbihPulsing] = useState(false);

  // Compass needle animation
  const [compassDegree, setCompassDegree] = useState(selectedProvince.qiblaAngle);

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
    setIsLoadingTimes(true);
    setCompassDegree(selectedProvince.qiblaAngle);

    fetchPrayerTimes(selectedProvince.slug).then((data) => {
      if (!isMounted) return;
      setPrayerData(data.times);
      const state = calculateVakitState(data.times, new Date());
      setVakitState(state);
      setIsLoadingTimes(false);
    }).catch(() => {
      if (isMounted) setIsLoadingTimes(false);
    });

    return () => { isMounted = false; };
  }, [selectedProvince]);

  // Live timer tick every second for real-time countdown & progress
  useEffect(() => {
    if (!prayerData) return;

    const timer = setInterval(() => {
      const state = calculateVakitState(prayerData, new Date());
      setVakitState(state);
    }, 1000);

    return () => clearInterval(timer);
  }, [prayerData]);

  // Initial load from live daily dashboard API (Ayet, Hadis, Söz)
  useEffect(() => {
    let isMounted = true;
    fetchDailyDashboard().then((dash) => {
      if (!isMounted) return;
      if (dash.verse) setVerse(dash.verse);
      if (dash.hadith) setHadith(dash.hadith);
      if (dash.wisdom) setWisdom(dash.wisdom);
    }).catch(() => {
      // fallback already in place
    });
    return () => { isMounted = false; };
  }, []);

  // Live reload from server API (Playground style)
  const handleRefreshContent = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsLoadingContent(true);
    try {
      if (activeTab === 'ayah') {
        const newVerse = await fetchRandomAyah();
        setVerse(newVerse);
      } else if (activeTab === 'hadith') {
        const newHadith = await fetchRandomHadith();
        setHadith(newHadith);
      } else {
        const newWisdom = await fetchRandomWisdom();
        setWisdom(newWisdom);
      }
    } catch {
      // fallback
    } finally {
      setIsLoadingContent(false);
    }
  };

  // Tasbih increment handler
  const handleTasbihIncrement = (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsTasbihPulsing(true);
    setTimeout(() => setIsTasbihPulsing(false), 180);

    // Vibration API if supported
    if (typeof window !== 'undefined' && window.navigator && 'vibrate' in window.navigator) {
      try {
        window.navigator.vibrate(30);
      } catch {
        // ignore
      }
    }

    const nextCount = tasbihCount + 1;
    if (nextCount > 33) {
      setTasbihCount(1);
      setTasbihPhraseIdx((prev) => (prev + 1) % TASBIH_PHRASES.length);
    } else {
      setTasbihCount(nextCount);
    }
  };

  const filteredProvinces = TURKEY_PROVINCES.filter(p => 
    p.name.toLowerCase().includes(citySearch.toLowerCase())
  );

  return (
    <div className="relative w-full max-w-[320px] sm:max-w-[350px]">
      
      {/* Decorative border ambient glow */}
      <div className="absolute -inset-1.5 bg-gradient-to-tr from-emerald-500/30 to-sky-500/20 rounded-[38px] blur-xl opacity-75 animate-pulse pointer-events-none" />

      {/* Smartphone Device Shell */}
      <div className="relative rounded-[36px] bg-[#070b14] border-2 border-white/[0.12] shadow-2xl p-4 overflow-hidden select-none">
        
        {/* Dynamic Island / Notch with Live Clock */}
        <div className="relative w-full mb-3 flex items-center justify-between text-[10px] text-slate-400 px-1">
          <span className="font-mono font-bold text-slate-300">
            {vakitState?.currentTimeStr || "16:45"}
          </span>

          <div className="w-24 h-4 bg-black rounded-full border border-white/10 flex items-center justify-center gap-1.5 shadow-inner">
            <div className="w-2 h-2 rounded-full bg-emerald-400/90 shadow-[0_0_6px_rgba(52,211,153,0.8)] animate-pulse" />
            <div className="w-2 h-2 rounded-full bg-slate-800" />
          </div>

          <div className="flex items-center gap-1 text-[9px] text-emerald-400 font-semibold">
            <span>5G</span>
            <span>100%</span>
          </div>
        </div>

        {/* App Screen Content Feed */}
        <div className="space-y-3">
          
          {/* ================= CARD 1: GOOGLE-STYLE CANLI NAMAZ VAKİTLERİ ================= */}
          <div className="relative p-3.5 rounded-2xl bg-gradient-to-br from-emerald-950/45 via-slate-900/70 to-slate-950/80 border border-emerald-500/25 backdrop-blur-md shadow-lg transition-all">
            
            {/* Header: City Selector + Active Vakit Pill */}
            <div className="flex items-center justify-between text-[11px] text-slate-300 mb-1.5 relative">
              
              {/* Clickable City Selector with Persisted Storage */}
              <div className="relative">
                <button
                  type="button"
                  onClick={() => setIsCityDropdownOpen(!isCityDropdownOpen)}
                  className="flex items-center gap-1 hover:text-white transition-colors bg-white/5 hover:bg-white/10 px-2 py-0.5 rounded-full border border-white/10 text-[11px] font-medium"
                >
                  <MapPin className="w-3 h-3 text-emerald-400" />
                  <span>{selectedProvince.name}</span>
                  {isLoadingTimes ? (
                    <RotateCw className="w-2.5 h-2.5 text-emerald-400 ml-0.5 animate-spin" />
                  ) : (
                    <ChevronDown className="w-2.5 h-2.5 text-slate-400 ml-0.5" />
                  )}
                </button>

                {/* City Picker Dropdown */}
                {isCityDropdownOpen && (
                  <div className="absolute left-0 top-7 z-50 w-48 max-h-48 overflow-y-auto bg-slate-900/95 border border-emerald-500/30 rounded-xl shadow-2xl p-1 text-left backdrop-blur-xl animate-fade-in">
                    <input
                      type="text"
                      placeholder="İl/İlçe ara veya yaz..."
                      value={citySearch}
                      onChange={(e) => setCitySearch(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' && citySearch.trim()) {
                          const matched = filteredProvinces[0];
                          if (matched && matched.name.toLowerCase() === citySearch.trim().toLowerCase()) {
                            setSelectedProvince(matched);
                            saveSelectedProvince(matched);
                          } else {
                            const custom: Province = matched || {
                              id: 999,
                              name: citySearch.trim(),
                              slug: citySearch.trim().toLowerCase().replace(/[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]/g, '-'),
                              qiblaAngle: 160,
                              qiblaDirection: 'Güneydoğu'
                            };
                            setSelectedProvince(custom);
                            saveSelectedProvince(custom);
                          }
                          setIsCityDropdownOpen(false);
                          setCitySearch('');
                        }
                      }}
                      className="w-full px-2 py-1 mb-1 text-[11px] bg-slate-800 text-white rounded-lg border border-white/10 outline-none focus:border-emerald-500/50"
                      autoFocus
                    />
                    <div className="space-y-0.5 max-h-36 overflow-y-auto pr-1">
                      {citySearch.trim() && !TURKEY_PROVINCES.some(p => p.name.toLowerCase() === citySearch.trim().toLowerCase()) && (
                        <button
                          type="button"
                          onClick={() => {
                            const custom: Province = {
                              id: 999,
                              name: citySearch.trim(),
                              slug: citySearch.trim().toLowerCase().replace(/[^a-zA-Z0-9çğıöşüÇĞİÖŞÜ]/g, '-'),
                              qiblaAngle: 160,
                              qiblaDirection: 'Güneydoğu'
                            };
                            setSelectedProvince(custom);
                            saveSelectedProvince(custom);
                            setIsCityDropdownOpen(false);
                            setCitySearch('');
                          }}
                          className="w-full text-left px-2 py-1.5 rounded-md text-[11px] bg-emerald-500/20 text-emerald-300 font-semibold hover:bg-emerald-500/30 mb-1 flex items-center justify-between"
                        >
                          <span className="truncate">"{citySearch.trim()}" Kaydet</span>
                          <Check className="w-3 h-3 text-emerald-400 shrink-0" />
                        </button>
                      )}
                      {filteredProvinces.slice(0, 20).map((prov) => (
                        <button
                          key={prov.id}
                          type="button"
                          onClick={() => {
                            setSelectedProvince(prov);
                            saveSelectedProvince(prov);
                            setIsCityDropdownOpen(false);
                            setCitySearch('');
                          }}
                          className={`w-full text-left px-2 py-1 rounded-md text-[11px] flex items-center justify-between ${
                            selectedProvince.id === prov.id
                              ? 'bg-emerald-500/20 text-emerald-300 font-bold'
                              : 'text-slate-300 hover:bg-white/5'
                          }`}
                        >
                          <span>{prov.name}</span>
                          {selectedProvince.id === prov.id && (
                            <Check className="w-3 h-3 text-emerald-400" />
                          )}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* Current Active Vakit Status Badge */}
              <div className="flex items-center gap-1 bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 px-2 py-0.5 rounded-full text-[10px] font-bold">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-ping mr-0.5" />
                <span>{vakitState?.currentVakit?.label || "İkindi"} Vakti</span>
              </div>
            </div>

            {/* Time Display & Next Prayer Countdown */}
            <div className="flex items-baseline justify-between pt-0.5">
              <div>
                <span className="text-2xl font-black text-white tracking-tight">
                  {vakitState?.currentVakit?.time || "15:24"}
                </span>
                <span className="text-[10px] text-slate-400 block -mt-1 font-mono">
                  {vakitState?.hijriDateStr || "Diyanet Senkronize"}
                </span>
              </div>

              <div className="text-right">
                <span className="text-[11px] text-slate-300 font-semibold block">
                  {vakitState?.nextVakit?.label || "Akşam"}: {vakitState?.nextVakit?.time || "17:56"}
                </span>
                <span className="text-[10px] font-mono text-emerald-400 font-bold block">
                  ({vakitState?.timeRemainingStr || "-01:23:45"})
                </span>
              </div>
            </div>

            {/* Live Progress Bar towards Next Vakit */}
            <div className="mt-2.5 w-full bg-white/5 h-1.5 rounded-full overflow-hidden border border-white/5">
              <div 
                className="bg-gradient-to-r from-emerald-500 to-teal-400 h-full rounded-full shadow-[0_0_8px_rgba(16,185,129,0.8)] transition-all duration-1000 ease-linear"
                style={{ width: `${vakitState?.progressPercent || 65}%` }}
              />
            </div>

            {/* Google-Style 6-Vakit Horizontal Micro-Bar */}
            <div className="mt-2.5 pt-2 border-t border-white/10 grid grid-cols-6 gap-1 text-center">
              {vakitState?.allVakits.map((v) => (
                <div
                  key={v.key}
                  className={`py-1 px-0.5 rounded-lg transition-all ${
                    v.isCurrent
                      ? 'bg-emerald-500/25 border border-emerald-400/50 shadow-[0_0_10px_rgba(16,185,129,0.3)]'
                      : 'bg-white/[0.02] border border-white/[0.04]'
                  }`}
                >
                  <span className={`text-[8.5px] block truncate font-medium ${
                    v.isCurrent ? 'text-emerald-300 font-bold' : 'text-slate-400'
                  }`}>
                    {v.label}
                  </span>
                  <span className={`text-[10px] font-bold block tracking-tighter ${
                    v.isCurrent ? 'text-white' : 'text-slate-300'
                  }`}>
                    {v.time}
                  </span>
                </div>
              ))}
            </div>

          </div>

          {/* ================= CARD 2: DİNAMİK İSLAMİ İÇERİK (AYET / HADİS / SÖZ - API PLAYGROUND SENKRON) ================= */}
          <div className="p-3 rounded-2xl bg-white/[0.03] border border-white/[0.08] space-y-2 group hover:border-emerald-500/30 transition-all">
            
            {/* Interactive Tab Switcher & Playground Refresh Button */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1 bg-black/40 p-0.5 rounded-lg border border-white/5">
                <button
                  type="button"
                  onClick={() => setActiveTab('ayah')}
                  className={`px-2 py-0.5 rounded-md text-[10px] font-semibold transition-all flex items-center gap-1 ${
                    activeTab === 'ayah'
                      ? 'bg-emerald-500/25 text-emerald-300 shadow-sm border border-emerald-500/30'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <BookOpen className="w-2.5 h-2.5" />
                  <span>Ayet</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('hadith')}
                  className={`px-2 py-0.5 rounded-md text-[10px] font-semibold transition-all flex items-center gap-1 ${
                    activeTab === 'hadith'
                      ? 'bg-sky-500/25 text-sky-300 shadow-sm border border-sky-500/30'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Scroll className="w-2.5 h-2.5" />
                  <span>Hadis</span>
                </button>

                <button
                  type="button"
                  onClick={() => setActiveTab('wisdom')}
                  className={`px-2 py-0.5 rounded-md text-[10px] font-semibold transition-all flex items-center gap-1 ${
                    activeTab === 'wisdom'
                      ? 'bg-amber-500/25 text-amber-300 shadow-sm border border-amber-500/30'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  <Sparkles className="w-2.5 h-2.5" />
                  <span>Söz</span>
                </button>
              </div>

              {/* Refresh Button (API Playground Live Fetch) */}
              <div className="flex items-center gap-1.5">
                <span className="text-[9px] text-emerald-400/80 font-mono hidden sm:inline">
                  Canlı API
                </span>
                <button
                  type="button"
                  onClick={handleRefreshContent}
                  disabled={isLoadingContent}
                  title="Sunucudan yeni içerik al (API Playground)"
                  className="p-1 rounded-md bg-white/5 hover:bg-emerald-500/20 text-slate-400 hover:text-emerald-300 transition-colors disabled:opacity-50"
                >
                  <RotateCw className={`w-3 h-3 ${isLoadingContent ? 'animate-spin text-emerald-400' : ''}`} />
                </button>
              </div>
            </div>

            {/* Tab 1: Ayet Content */}
            {activeTab === 'ayah' && (
              <div className="space-y-1.5 animate-fade-in">
                <div className="flex items-center justify-between text-[10px] text-emerald-400 font-medium">
                  <span className="font-semibold">{verse.surahNameTr}</span>
                  <span className="font-mono">{verse.ayahNumber}. Ayet</span>
                </div>
                {verse.ayahTextAr && (
                  <p className="text-right text-sm font-serif text-emerald-200/90 leading-relaxed font-semibold tracking-wide py-0.5 line-clamp-2" dir="rtl">
                    {verse.ayahTextAr}
                  </p>
                )}
                <p className="text-[11px] text-slate-300 italic leading-snug line-clamp-3">
                  "{verse.ayahTextTr}"
                </p>
              </div>
            )}

            {/* Tab 2: Hadis Content */}
            {activeTab === 'hadith' && (
              <div className="space-y-1.5 animate-fade-in">
                <div className="flex items-center justify-between text-[10px] text-sky-400 font-medium">
                  <span className="font-semibold truncate max-w-[170px]">{hadith.sourceTr}</span>
                  {hadith.narrator && (
                    <span className="text-slate-400 text-[9px] truncate max-w-[100px]">{hadith.narrator}</span>
                  )}
                </div>
                {hadith.textAr && (
                  <p className="text-right text-xs font-serif text-sky-200/90 leading-relaxed line-clamp-2" dir="rtl">
                    {hadith.textAr}
                  </p>
                )}
                <p className="text-[11px] text-slate-300 leading-snug line-clamp-3">
                  "{hadith.textTr}"
                </p>
              </div>
            )}

            {/* Tab 3: Hikmet / Söz Content */}
            {activeTab === 'wisdom' && (
              <div className="space-y-1.5 animate-fade-in">
                <div className="flex items-center justify-between text-[10px] text-amber-400 font-medium">
                  <span className="font-semibold">{wisdom.author}</span>
                  <span className="text-[9px] text-slate-400">Günün Sözü</span>
                </div>
                <p className="text-[11px] text-slate-200 leading-snug line-clamp-4 italic">
                  "{wisdom.text}"
                </p>
              </div>
            )}

          </div>

          {/* ================= CARD 3 & 4: CANLI KIBLE & İNTERAKTİF ZİKİRMATİK ================= */}
          <div className="grid grid-cols-2 gap-2.5">
            
            {/* Canlı Kıble Pusulası Micro-Widget */}
            <div className="p-2.5 rounded-2xl bg-white/[0.03] border border-white/[0.08] text-center flex flex-col justify-between group hover:border-sky-500/30 transition-colors">
              <div className="relative w-8 h-8 mx-auto mb-1 flex items-center justify-center">
                <Compass 
                  className="w-7 h-7 text-sky-400 transition-transform duration-700 ease-out" 
                  style={{ transform: `rotate(${compassDegree}deg)` }}
                />
                <div className="absolute w-1.5 h-1.5 rounded-full bg-rose-500 shadow-[0_0_6px_rgba(244,63,94,0.9)]" />
              </div>
              <div>
                <span className="text-[11px] font-bold text-white block">
                  {selectedProvince.qiblaAngle}° {selectedProvince.qiblaDirection}
                </span>
                <span className="text-[9px] text-slate-400">Canlı Kıble Açısı</span>
              </div>
            </div>

            {/* İnteraktif Zikirmatik Micro-Widget */}
            <button
              type="button"
              onClick={handleTasbihIncrement}
              className={`p-2.5 rounded-2xl bg-white/[0.03] border text-center transition-all cursor-pointer flex flex-col justify-between ${
                isTasbihPulsing 
                  ? 'border-emerald-400/80 bg-emerald-500/15 scale-95' 
                  : 'border-white/[0.08] hover:border-emerald-500/30'
              }`}
            >
              <div className="w-7 h-7 rounded-full border-2 border-emerald-400/70 mx-auto mb-1 flex items-center justify-center text-[10px] text-emerald-400 font-extrabold shadow-[0_0_8px_rgba(16,185,129,0.3)]">
                {tasbihCount}
              </div>
              <div>
                <span className="text-[11px] font-bold text-white block truncate">
                  {TASBIH_PHRASES[tasbihPhraseIdx].text}
                </span>
                <span className="text-[9px] text-emerald-400/90 font-medium">
                  +1 Dokun (Zikir)
                </span>
              </div>
            </button>

          </div>

          {/* ================= CARD 5: GOOGLE PLAY STORE CTA ================= */}
          <a
            href={GOOGLE_PLAY_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full py-2.5 px-3 rounded-xl bg-gradient-to-r from-emerald-600/30 via-emerald-500/30 to-teal-600/30 hover:from-emerald-600/50 hover:to-teal-600/50 border border-emerald-500/50 text-emerald-300 text-xs font-bold flex items-center justify-center gap-1.5 transition-all shadow-[0_0_15px_rgba(16,185,129,0.2)]"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Google Play'den Ücretsiz Edin</span>
          </a>

        </div>

      </div>

    </div>
  );
};
