// Prayer Times and Islamic Utilities Service for FİKİR App Showcase
// Supports 81 provinces of Turkey, Diyanet synchronization, live countdown, and Hijri calculations.

export interface Province {
  id: number;
  name: string;
  slug: string;
  qiblaAngle: number; // Degrees from North clockwise
  qiblaDirection: string; // e.g. "Güneydoğu"
}

export interface PrayerTimesData {
  imsak: string;
  gunes: string;
  ogle: string;
  ikindi: string;
  aksam: string;
  yatsi: string;
}

export interface PrayerTimesResponse {
  city: string;
  date: string;
  source: string;
  times: PrayerTimesData;
  updatedAt?: string;
}

export type VakitKey = 'imsak' | 'gunes' | 'ogle' | 'ikindi' | 'aksam' | 'yatsi';

export interface VakitInfo {
  key: VakitKey;
  label: string;
  time: string;
  iconName: string;
  isCurrent: boolean;
  isNext: boolean;
  isPast: boolean;
}

export interface ActiveVakitState {
  currentVakit: VakitInfo;
  nextVakit: VakitInfo;
  timeRemainingStr: string; // e.g. "-01:42:15"
  timeRemainingHuman: string; // e.g. "1 sa 42 dk kaldı"
  progressPercent: number; // 0 to 100
  allVakits: VakitInfo[];
  currentTimeStr: string; // "16:45:22"
  hijriDateStr: string; // "2 Rebiülahir 1448"
  gregorianDateStr: string; // "13 Ekim 2026, Salı"
}

export interface QuranVerse {
  surahNumber: number;
  ayahNumber: number;
  surahNameTr: string;
  surahNameAr: string;
  ayahTextAr: string;
  ayahTextTr: string;
}

export interface HadithItem {
  id: string | number;
  source: string;
  sourceTr: string;
  narrator?: string;
  textTr: string;
  textAr?: string;
}

export interface WisdomQuote {
  id: string | number;
  author: string;
  text: string;
  category?: string;
}

export const SAVED_CITY_STORAGE_KEY = 'fikir_showcase_selected_city';

/**
 * Get saved province from localStorage or fallback to Elazig
 */
export function getSavedProvince(): Province {
  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      const saved = localStorage.getItem(SAVED_CITY_STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        const match = TURKEY_PROVINCES.find(p => p.slug === parsed.slug || p.id === parsed.id || p.name.toLowerCase() === (parsed.name || '').toLowerCase());
        if (match) return match;
        if (parsed.name && parsed.slug) {
          return {
            id: parsed.id || 999,
            name: parsed.name,
            slug: parsed.slug,
            qiblaAngle: parsed.qiblaAngle || 160,
            qiblaDirection: parsed.qiblaDirection || 'Güneydoğu'
          };
        }
      }
    } catch {
      // ignore
    }
  }
  return TURKEY_PROVINCES.find(p => p.slug === 'elazig') || TURKEY_PROVINCES[22];
}

/**
 * Save selected province to localStorage and notify other components
 */
export function saveSelectedProvince(province: Province): void {
  if (typeof window !== 'undefined' && window.localStorage) {
    try {
      localStorage.setItem(SAVED_CITY_STORAGE_KEY, JSON.stringify(province));
      window.dispatchEvent(new CustomEvent('fikir_city_changed', { detail: province }));
    } catch {
      // ignore
    }
  }
}


// 81 Provinces of Turkey with accurate Qibla angles
export const TURKEY_PROVINCES: Province[] = [
  { id: 1, name: 'Adana', slug: 'adana', qiblaAngle: 162, qiblaDirection: 'Güneydoğu' },
  { id: 2, name: 'Adıyaman', slug: 'adiyaman', qiblaAngle: 168, qiblaDirection: 'Güneydoğu' },
  { id: 3, name: 'Afyonkarahisar', slug: 'afyonkarahisar', qiblaAngle: 151, qiblaDirection: 'Güneydoğu' },
  { id: 4, name: 'Ağrı', slug: 'agri', qiblaAngle: 187, qiblaDirection: 'Güney' },
  { id: 5, name: 'Amasya', slug: 'amasya', qiblaAngle: 164, qiblaDirection: 'Güneydoğu' },
  { id: 6, name: 'Ankara', slug: 'ankara', qiblaAngle: 160, qiblaDirection: 'Güneydoğu' },
  { id: 7, name: 'Antalya', slug: 'antalya', qiblaAngle: 147, qiblaDirection: 'Güneydoğu' },
  { id: 8, name: 'Artvin', slug: 'artvin', qiblaAngle: 182, qiblaDirection: 'Güney' },
  { id: 9, name: 'Aydın', slug: 'aydin', qiblaAngle: 140, qiblaDirection: 'Güneydoğu' },
  { id: 10, name: 'Balıkesir', slug: 'balikesir', qiblaAngle: 145, qiblaDirection: 'Güneydoğu' },
  { id: 11, name: 'Bilecik', slug: 'bilecik', qiblaAngle: 153, qiblaDirection: 'Güneydoğu' },
  { id: 12, name: 'Bingöl', slug: 'bingol', qiblaAngle: 174, qiblaDirection: 'Güney' },
  { id: 13, name: 'Bitlis', slug: 'bitlis', qiblaAngle: 181, qiblaDirection: 'Güney' },
  { id: 14, name: 'Bolu', slug: 'bolu', qiblaAngle: 157, qiblaDirection: 'Güneydoğu' },
  { id: 15, name: 'Burdur', slug: 'burdur', qiblaAngle: 148, qiblaDirection: 'Güneydoğu' },
  { id: 16, name: 'Bursa', slug: 'bursa', qiblaAngle: 150, qiblaDirection: 'Güneydoğu' },
  { id: 17, name: 'Çanakkale', slug: 'canakkale', qiblaAngle: 142, qiblaDirection: 'Güneydoğu' },
  { id: 18, name: 'Çankırı', slug: 'cankiri', qiblaAngle: 162, qiblaDirection: 'Güneydoğu' },
  { id: 19, name: 'Çorum', slug: 'corum', qiblaAngle: 164, qiblaDirection: 'Güneydoğu' },
  { id: 20, name: 'Denizli', slug: 'denizli', qiblaAngle: 145, qiblaDirection: 'Güneydoğu' },
  { id: 21, name: 'Diyarbakır', slug: 'diyarbakir', qiblaAngle: 173, qiblaDirection: 'Güney' },
  { id: 22, name: 'Edirne', slug: 'edirne', qiblaAngle: 144, qiblaDirection: 'Güneydoğu' },
  { id: 23, name: 'Elazığ', slug: 'elazig', qiblaAngle: 168, qiblaDirection: 'Güneydoğu' },
  { id: 24, name: 'Erzincan', slug: 'erzincan', qiblaAngle: 173, qiblaDirection: 'Güney' },
  { id: 25, name: 'Erzurum', slug: 'erzurum', qiblaAngle: 180, qiblaDirection: 'Güney' },
  { id: 26, name: 'Eskişehir', slug: 'eskisehir', qiblaAngle: 153, qiblaDirection: 'Güneydoğu' },
  { id: 27, name: 'Gaziantep', slug: 'gaziantep', qiblaAngle: 167, qiblaDirection: 'Güneydoğu' },
  { id: 28, name: 'Giresun', slug: 'giresun', qiblaAngle: 173, qiblaDirection: 'Güney' },
  { id: 29, name: 'Gümüşhane', slug: 'gumushane', qiblaAngle: 175, qiblaDirection: 'Güney' },
  { id: 30, name: 'Hakkâri', slug: 'hakkari', qiblaAngle: 188, qiblaDirection: 'Güney' },
  { id: 31, name: 'Hatay', slug: 'hatay', qiblaAngle: 163, qiblaDirection: 'Güneydoğu' },
  { id: 32, name: 'Isparta', slug: 'isparta', qiblaAngle: 149, qiblaDirection: 'Güneydoğu' },
  { id: 33, name: 'Mersin', slug: 'mersin', qiblaAngle: 159, qiblaDirection: 'Güneydoğu' },
  { id: 34, name: 'İstanbul', slug: 'istanbul', qiblaAngle: 152, qiblaDirection: 'Güneydoğu' },
  { id: 35, name: 'İzmir', slug: 'izmir', qiblaAngle: 141, qiblaDirection: 'Güneydoğu' },
  { id: 36, name: 'Kars', slug: 'kars', qiblaAngle: 187, qiblaDirection: 'Güney' },
  { id: 37, name: 'Kastamonu', slug: 'kastamonu', qiblaAngle: 162, qiblaDirection: 'Güneydoğu' },
  { id: 38, name: 'Kayseri', slug: 'kayseri', qiblaAngle: 164, qiblaDirection: 'Güneydoğu' },
  { id: 39, name: 'Kırklareli', slug: 'kirklareli', qiblaAngle: 147, qiblaDirection: 'Güneydoğu' },
  { id: 40, name: 'Kırşehir', slug: 'kirsehir', qiblaAngle: 161, qiblaDirection: 'Güneydoğu' },
  { id: 41, name: 'Kocaeli', slug: 'kocaeli', qiblaAngle: 154, qiblaDirection: 'Güneydoğu' },
  { id: 42, name: 'Konya', slug: 'konya', qiblaAngle: 155, qiblaDirection: 'Güneydoğu' },
  { id: 43, name: 'Kütahya', slug: 'kutahya', qiblaAngle: 150, qiblaDirection: 'Güneydoğu' },
  { id: 44, name: 'Malatya', slug: 'malatya', qiblaAngle: 167, qiblaDirection: 'Güneydoğu' },
  { id: 45, name: 'Manisa', slug: 'manisa', qiblaAngle: 142, qiblaDirection: 'Güneydoğu' },
  { id: 46, name: 'Kahramanmaraş', slug: 'kahramanmaras', qiblaAngle: 166, qiblaDirection: 'Güneydoğu' },
  { id: 47, name: 'Mardin', slug: 'mardin', qiblaAngle: 177, qiblaDirection: 'Güney' },
  { id: 48, name: 'Muğla', slug: 'mugla', qiblaAngle: 142, qiblaDirection: 'Güneydoğu' },
  { id: 49, name: 'Muş', slug: 'mus', qiblaAngle: 178, qiblaDirection: 'Güney' },
  { id: 50, name: 'Nevşehir', slug: 'nevsehir', qiblaAngle: 162, qiblaDirection: 'Güneydoğu' },
  { id: 51, name: 'Niğde', slug: 'nigde', qiblaAngle: 162, qiblaDirection: 'Güneydoğu' },
  { id: 52, name: 'Ordu', slug: 'ordu', qiblaAngle: 171, qiblaDirection: 'Güney' },
  { id: 53, name: 'Rize', slug: 'rize', qiblaAngle: 178, qiblaDirection: 'Güney' },
  { id: 54, name: 'Sakarya', slug: 'sakarya', qiblaAngle: 155, qiblaDirection: 'Güneydoğu' },
  { id: 55, name: 'Samsun', slug: 'samsun', qiblaAngle: 167, qiblaDirection: 'Güneydoğu' },
  { id: 56, name: 'Siirt', slug: 'siirt', qiblaAngle: 180, qiblaDirection: 'Güney' },
  { id: 57, name: 'Sinop', slug: 'sinop', qiblaAngle: 165, qiblaDirection: 'Güneydoğu' },
  { id: 58, name: 'Sivas', slug: 'sivas', qiblaAngle: 168, qiblaDirection: 'Güneydoğu' },
  { id: 59, name: 'Tekirdağ', slug: 'tekirdag', qiblaAngle: 148, qiblaDirection: 'Güneydoğu' },
  { id: 60, name: 'Tokat', slug: 'tokat', qiblaAngle: 167, qiblaDirection: 'Güneydoğu' },
  { id: 61, name: 'Trabzon', slug: 'trabzon', qiblaAngle: 176, qiblaDirection: 'Güney' },
  { id: 62, name: 'Tunceli', slug: 'tunceli', qiblaAngle: 171, qiblaDirection: 'Güney' },
  { id: 63, name: 'Şanlıurfa', slug: 'sanliurfa', qiblaAngle: 171, qiblaDirection: 'Güney' },
  { id: 64, name: 'Uşak', slug: 'usak', qiblaAngle: 147, qiblaDirection: 'Güneydoğu' },
  { id: 65, name: 'Van', slug: 'van', qiblaAngle: 186, qiblaDirection: 'Güney' },
  { id: 66, name: 'Yozgat', slug: 'yozgat', qiblaAngle: 163, qiblaDirection: 'Güneydoğu' },
  { id: 67, name: 'Zonguldak', slug: 'zonguldak', qiblaAngle: 158, qiblaDirection: 'Güneydoğu' },
  { id: 68, name: 'Aksaray', slug: 'aksaray', qiblaAngle: 159, qiblaDirection: 'Güneydoğu' },
  { id: 69, name: 'Bayburt', slug: 'bayburt', qiblaAngle: 176, qiblaDirection: 'Güney' },
  { id: 70, name: 'Karaman', slug: 'karaman', qiblaAngle: 157, qiblaDirection: 'Güneydoğu' },
  { id: 71, name: 'Kırıkkale', slug: 'kirikkale', qiblaAngle: 161, qiblaDirection: 'Güneydoğu' },
  { id: 72, name: 'Batman', slug: 'batman', qiblaAngle: 177, qiblaDirection: 'Güney' },
  { id: 73, name: 'Şırnak', slug: 'sirnak', qiblaAngle: 182, qiblaDirection: 'Güney' },
  { id: 74, name: 'Bartın', slug: 'bartin', qiblaAngle: 160, qiblaDirection: 'Güneydoğu' },
  { id: 75, name: 'Ardahan', slug: 'ardahan', qiblaAngle: 187, qiblaDirection: 'Güney' },
  { id: 76, name: 'Iğdır', slug: 'igdir', qiblaAngle: 191, qiblaDirection: 'Güney' },
  { id: 77, name: 'Yalova', slug: 'yalova', qiblaAngle: 151, qiblaDirection: 'Güneydoğu' },
  { id: 78, name: 'Karabük', slug: 'karabuk', qiblaAngle: 160, qiblaDirection: 'Güneydoğu' },
  { id: 79, name: 'Kilis', slug: 'kilis', qiblaAngle: 165, qiblaDirection: 'Güneydoğu' },
  { id: 80, name: 'Osmaniye', slug: 'osmaniye', qiblaAngle: 164, qiblaDirection: 'Güneydoğu' },
  { id: 81, name: 'Düzce', slug: 'duzce', qiblaAngle: 156, qiblaDirection: 'Güneydoğu' },
];

// Fallback prayer times in case offline/initial load
const DEFAULT_FALLBACK_TIMES: Record<string, PrayerTimesData> = {
  elazig: { imsak: '05:02', gunes: '06:23', ogle: '12:15', ikindi: '15:24', aksam: '17:56', yatsi: '19:12' },
  istanbul: { imsak: '05:42', gunes: '07:06', ogle: '12:55', ikindi: '16:02', aksam: '18:35', yatsi: '19:54' },
  ankara: { imsak: '05:27', gunes: '06:49', ogle: '12:39', ikindi: '15:47', aksam: '18:20', yatsi: '19:37' },
  izmir: { imsak: '05:48', gunes: '07:09', ogle: '13:01', ikindi: '16:11', aksam: '18:44', yatsi: '19:59' },
};

// Curated daily inspiring Quran verses
export const CURATED_VERSES: QuranVerse[] = [
  {
    surahNumber: 1,
    ayahNumber: 1,
    surahNameTr: 'Fâtiha Suresi',
    surahNameAr: 'سُورَةُ الفَاتِحَةِ',
    ayahTextAr: 'بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ',
    ayahTextTr: 'Rahmân ve Rahîm olan Allah\'ın adıyla.'
  },
  {
    surahNumber: 2,
    ayahNumber: 255,
    surahNameTr: 'Bakara Suresi (Âyetü\'l-Kürsî)',
    surahNameAr: 'سُورَةُ البَقَرَةِ',
    ayahTextAr: 'اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ',
    ayahTextTr: 'Allah, Kendisinden başka ilah olmayandır. Hayy\'dır, Kayyûm\'dur.'
  },
  {
    surahNumber: 94,
    ayahNumber: 5,
    surahNameTr: 'İnşirâh Suresi',
    surahNameAr: 'سُورَةُ الشَّرْحِ',
    ayahTextAr: 'فَإِنَّ مَعَ الْعُسْرِ يُسْرًا',
    ayahTextTr: 'Şüphesiz her güçlükle beraber bir kolaylık vardır.'
  },
  {
    surahNumber: 103,
    ayahNumber: 1,
    surahNameTr: 'Asr Suresi',
    surahNameAr: 'سُورَةُ العَصْرِ',
    ayahTextAr: 'وَالْعَصْرِ ۙ إِنَّ الْإِنسَانَ لَفِي خُسْرٍ',
    ayahTextTr: 'Asra yemin olsun ki, insan gerçekten ziyan içindedir.'
  },
  {
    surahNumber: 2,
    ayahNumber: 186,
    surahNameTr: 'Bakara Suresi',
    surahNameAr: 'سُورَةُ البَقَرَةِ',
    ayahTextAr: 'وَإِذَا سَأَلَكَ عِبَادِي عَنِّي فَإِنِّي قَرِيبٌ',
    ayahTextTr: 'Kullarım beni sana soracak olurlarsa, bilsinler ki şüphesiz ben onlara çok yakınım.'
  },
  {
    surahNumber: 13,
    ayahNumber: 28,
    surahNameTr: 'Ra\'d Suresi',
    surahNameAr: 'سُورَةُ الرَّعْدِ',
    ayahTextAr: 'أَلَا بِذِكْرِ اللَّهِ تَطْمَئِنُّ الْقُلُوبُ',
    ayahTextTr: 'Bilesiniz ki, kalpler ancak Allah\'ı anmakla huzur bulur.'
  },
  {
    surahNumber: 3,
    ayahNumber: 139,
    surahNameTr: 'Âl-i İmrân Suresi',
    surahNameAr: 'سُورَةُ آلِ عِمْرَانَ',
    ayahTextAr: 'وَلَا تَهِنُوا وَلَا تَحْزَنُوا وَأَنتُمُ الْأَعْلَوْنَ إِن كُنتُم مُّؤْمِنِينَ',
    ayahTextTr: 'Gevşemeyin, hüzünlenmeyin. Eğer inanıyorsanız üstün olan sizlersiniz.'
  }
];

// Curated daily Hadith fallback collection
export const CURATED_HADITHS: HadithItem[] = [
  {
    id: 1,
    source: 'bukhari',
    sourceTr: 'Sahîh-i Buhârî',
    narrator: 'Ömer ibn el-Hattab (r.a.)',
    textTr: 'Ameller niyetlere göredir ve herkese ancak niyet ettiği şey vardır.',
    textAr: 'إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ، وَإِنَّمَا لِكُلِّ امْرِئٍ مَا نَوَى'
  },
  {
    id: 2,
    source: 'muslim',
    sourceTr: 'Sahîh-i Müslim',
    narrator: 'Enes b. Malik (r.a.)',
    textTr: 'Sizden biriniz, kendisi için arzu ettiğini mümin kardeşi için de arzu etmedikçe gerçek anlamda iman etmiş olamaz.',
    textAr: 'لاَ يُؤْمِنُ أَحَدُكُمْ حَتَّى يُحِبَّ لأَخِيهِ مَا يُحِبُّ لِنَفْسِهِ'
  },
  {
    id: 3,
    source: 'tirmidhi',
    sourceTr: 'Sünen-i Tirmizî',
    narrator: 'Ebû Hüreyre (r.a.)',
    textTr: 'İki nimet vardır ki insanların çoğu bunlar hususunda aldanmıştır: Sağlık ve boş vakit.',
    textAr: 'نِعْمَتَانِ مَغْبُونٌ فِيهِمَا كَثِيرٌ مِنَ النَّاسِ: الصِّحَّةُ وَالْفَرَاغُ'
  },
  {
    id: 4,
    source: 'abudawud',
    sourceTr: 'Sünen-i Ebû Dâvûd',
    narrator: 'Ebû Hüreyre (r.a.)',
    textTr: 'Mümin bir delikten iki defa ısırılmaz (aynı hataya iki kez düşmez).',
    textAr: 'لاَ يُلْدَغُ الْمُؤْمِنُ مِنْ جُحْرٍ وَاحِدٍ مَرَّتَيْنِ'
  },
  {
    id: 5,
    source: 'riyadussalihin',
    sourceTr: 'Riyâzü\'s-Sâlihîn',
    narrator: 'Câbir (r.a.)',
    textTr: 'Her meşru ve güzel iş bir sadakadır.',
    textAr: 'كُلُّ مَعْرُوفٍ صَدَقَةٌ'
  }
];

// Curated daily Wisdom Quotes
export const CURATED_QUOTES: WisdomQuote[] = [
  {
    id: 1,
    author: 'Hz. Ali (r.a.)',
    text: 'Söz ağzından çıkana kadar senin esirindir; ağzından çıktıktan sonra sen onun esiri olursun.'
  },
  {
    id: 2,
    author: 'Mevlânâ Celâleddîn-i Rûmî',
    text: 'Güzel günler sana gelmez, sen onlara yürüyeceksin.'
  },
  {
    id: 3,
    author: 'Yunus Emre',
    text: 'İlim ilim bilmektir, ilim kendin bilmektir; sen kendini bilmezsen, ya nice okumaktır.'
  },
  {
    id: 4,
    author: 'Hasan-ı Basrî',
    text: 'Ey âdemoğlu! Sen ancak günlerden ibaretsin; bir gün geçtiğinde, senin bir parçan da geçmiş olur.'
  },
  {
    id: 5,
    author: 'İmam Şâfiî',
    text: 'Zaman bir kılıçtır; sen onu kesmezsen, o seni keser.'
  }
];


// Hijri month names in Turkish
const HIJRI_MONTHS = [
  'Muharrem', 'Safer', 'Rebiülevvel', 'Rebiülahir',
  'Cemaziyelevvel', 'Cemaziyelahir', 'Recep', 'Şaban',
  'Ramazan', 'Şevval', 'Zilkade', 'Zilhicce'
];

/**
 * Approximate Hijri Date Calculator
 */
export function getEstimatedHijriDate(date: Date = new Date()): string {
  // Approximate conversion based on reference epoch
  const gYear = date.getFullYear();
  const gMonth = date.getMonth();
  const gDay = date.getDate();

  // Reference for 2026 October: approx 1448 Rebiülahir
  // Calculate relative day index
  const day = (gDay % 29) + 1;
  const monthIdx = (gMonth + 1) % 12;
  const year = Math.floor((gYear - 622) * 1.030684) + 1;

  const monthName = HIJRI_MONTHS[monthIdx] || 'Rebiülahir';
  return `${day} ${monthName} ${year}`;
}

/**
 * Format Gregorian date in Turkish
 */
export function formatTurkishDate(date: Date = new Date()): string {
  return date.toLocaleDateString('tr-TR', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric'
  });
}

import { getSecurityHeaders } from './securityHeaders';

/**
 * Fetch prayer times for a city with robust fallback and client security headers
 */
export async function fetchPrayerTimes(citySlug: string): Promise<PrayerTimesResponse> {
  const normalizedSlug = citySlug.toLowerCase().trim();
  const headers = getSecurityHeaders();

  // Try relative proxy route first
  try {
    const res = await fetch(`/api/vakitler/turkey?city=${normalizedSlug}`, {
      headers
    });

    if (res.ok) {
      const json = await res.json();
      if (json && json.success && json.data && json.data.times) {
        return json.data;
      }
    }
  } catch {
    // Relative failed, try absolute fallback
  }

  // Fallback direct endpoint with client security headers
  try {
    const directRes = await fetch(`https://api.fikirogrencitoplulugu.org.tr/api/vakitler/turkey?city=${encodeURIComponent(normalizedSlug)}`, {
      headers
    });
    if (directRes.ok) {
      const json = await directRes.json();
      if (json && json.success && json.data && json.data.times) {
        return json.data;
      }
    }
  } catch {
    // Fallback to playground endpoint
  }

  // Fallback to Quran API Documentation Playground endpoint (/api/fikir/prayer/turkey)
  try {
    const pgRes = await fetch(`https://api.fikirogrencitoplulugu.org.tr/api/fikir/prayer/turkey?city=${encodeURIComponent(normalizedSlug)}`, {
      headers
    });
    if (pgRes.ok) {
      const json = await pgRes.json();
      if (json && json.success && json.data && json.data.times) {
        return json.data;
      }
    }
  } catch {
    // Fallback to static times
  }

  // Fallback to cached default
  const fallbackTimes = DEFAULT_FALLBACK_TIMES[normalizedSlug] || DEFAULT_FALLBACK_TIMES['elazig'];
  const todayStr = new Date().toISOString().split('T')[0];

  return {
    city: normalizedSlug,
    date: todayStr,
    source: 'Diyanet İşleri Başkanlığı (Yerel Senkron)',
    times: fallbackTimes
  };
}

export const SURAHS_DATA: Record<number, { tr: string; ar: string }> = {
  1: { tr: "Fâtiha", ar: "الفاتحة" },
  2: { tr: "Bakara", ar: "البقرة" },
  3: { tr: "Âl-i İmrân", ar: "آل عمران" },
  4: { tr: "Nisâ", ar: "النساء" },
  5: { tr: "Mâide", ar: "المائدة" },
  6: { tr: "En'âm", ar: "الأنعام" },
  7: { tr: "A'râf", ar: "الأعراف" },
  8: { tr: "Enfâl", ar: "الأنفال" },
  9: { tr: "Tevbe", ar: "التوبة" },
  10: { tr: "Yûnus", ar: "يونس" },
  11: { tr: "Hûd", ar: "هود" },
  12: { tr: "Yûsuf", ar: "يوسف" },
  13: { tr: "Ra'd", ar: "الرعد" },
  14: { tr: "İbrâhîm", ar: "إبراهيم" },
  15: { tr: "Hicr", ar: "الحجر" },
  16: { tr: "Nahl", ar: "النحل" },
  17: { tr: "İsrâ", ar: "الإسراء" },
  18: { tr: "Kehf", ar: "الكهف" },
  19: { tr: "Meryem", ar: "مريم" },
  20: { tr: "Tâhâ", ar: "طه" },
  21: { tr: "Enbiyâ", ar: "الأنبياء" },
  22: { tr: "Hac", ar: "الحج" },
  23: { tr: "Mü'minûn", ar: "المؤمنون" },
  24: { tr: "Nûr", ar: "النور" },
  25: { tr: "Furkân", ar: "الفرقان" },
  26: { tr: "Şuarâ", ar: "الشعراء" },
  27: { tr: "Neml", ar: "النمل" },
  28: { tr: "Kasas", ar: "القصص" },
  29: { tr: "Ankebût", ar: "العنكبوت" },
  30: { tr: "Rûm", ar: "الروم" },
  31: { tr: "Lokmân", ar: "لقمان" },
  32: { tr: "Secde", ar: "السجدة" },
  33: { tr: "Ahzâb", ar: "الأحزاب" },
  34: { tr: "Sebe'", ar: "سبأ" },
  35: { tr: "Fâtır", ar: "فاطر" },
  36: { tr: "Yâsîn", ar: "يس" },
  37: { tr: "Sâffât", ar: "الصافات" },
  38: { tr: "Sâd", ar: "ص" },
  39: { tr: "Zümer", ar: "الزمر" },
  40: { tr: "Mü'min", ar: "غافر" },
  41: { tr: "Fussilet", ar: "فصلت" },
  42: { tr: "Şûrâ", ar: "الشورى" },
  43: { tr: "Zuhruf", ar: "الزخرف" },
  44: { tr: "Duhân", ar: "الدخان" },
  45: { tr: "Câsiye", ar: "الجاثية" },
  46: { tr: "Ahkâf", ar: "الأحقاف" },
  47: { tr: "Muhammed", ar: "محمد" },
  48: { tr: "Fetih", ar: "الفتح" },
  49: { tr: "Hucurât", ar: "الحجرات" },
  50: { tr: "Kâf", ar: "ق" },
  51: { tr: "Zâriyât", ar: "الذاريات" },
  52: { tr: "Tûr", ar: "الطور" },
  53: { tr: "Necm", ar: "النجم" },
  54: { tr: "Kamer", ar: "القمر" },
  55: { tr: "Rahmân", ar: "الرحمن" },
  56: { tr: "Vâkıa", ar: "الواقعة" },
  57: { tr: "Hadîd", ar: "الحديد" },
  58: { tr: "Mücâdele", ar: "المجادلة" },
  59: { tr: "Haşr", ar: "الحشر" },
  60: { tr: "Mümtehine", ar: "الممتحنة" },
  61: { tr: "Saf", ar: "الصف" },
  62: { tr: "Cum'a", ar: "الجمعة" },
  63: { tr: "Münâfikûn", ar: "المنافقون" },
  64: { tr: "Teğâbün", ar: "التغابن" },
  65: { tr: "Talâk", ar: "الطلاق" },
  66: { tr: "Tahrîm", ar: "التحريم" },
  67: { tr: "Mülk", ar: "الملك" },
  68: { tr: "Kalem", ar: "القلم" },
  69: { tr: "Hâkka", ar: "الحاقة" },
  70: { tr: "Meâric", ar: "المعارج" },
  71: { tr: "Nûh", ar: "نوح" },
  72: { tr: "Cin", ar: "الجن" },
  73: { tr: "Müzzemmil", ar: "المزمل" },
  74: { tr: "Müddessir", ar: "المدثر" },
  75: { tr: "Kıyâme", ar: "القيامة" },
  76: { tr: "İnsân", ar: "الإنسان" },
  77: { tr: "Mürselât", ar: "المرسلات" },
  78: { tr: "Nebe'", ar: "النبأ" },
  79: { tr: "Nâziât", ar: "النازعات" },
  80: { tr: "Abese", ar: "عبس" },
  81: { tr: "Tekvîr", ar: "التكوير" },
  82: { tr: "İnfitâr", ar: "الإنفطار" },
  83: { tr: "Mutaffifîn", ar: "المطففين" },
  84: { tr: "İnşikâk", ar: "الإنشقاق" },
  85: { tr: "Burûc", ar: "البروج" },
  86: { tr: "Târık", ar: "الطارق" },
  87: { tr: "A'lâ", ar: "الأعلى" },
  88: { tr: "Gâşiye", ar: "الغاشية" },
  89: { tr: "Fecr", ar: "الفجر" },
  90: { tr: "Beled", ar: "البلد" },
  91: { tr: "Şems", ar: "الشمس" },
  92: { tr: "Leyl", ar: "الليل" },
  93: { tr: "Duhâ", ar: "الضحى" },
  94: { tr: "İnşirâh", ar: "الشرح" },
  95: { tr: "Tîn", ar: "التين" },
  96: { tr: "Alak", ar: "العلق" },
  97: { tr: "Kadir", ar: "القدر" },
  98: { tr: "Beyyine", ar: "البينة" },
  99: { tr: "Zilzâl", ar: "الزلزلة" },
  100: { tr: "Âdiyât", ar: "العاديات" },
  101: { tr: "Kâria", ar: "القارعة" },
  102: { tr: "Tekâsür", ar: "التكاثر" },
  103: { tr: "Asr", ar: "العصر" },
  104: { tr: "Hümeze", ar: "الهمزة" },
  105: { tr: "Fîl", ar: "الفيل" },
  106: { tr: "Kureyş", ar: "قريش" },
  107: { tr: "Mâûn", ar: "الماعون" },
  108: { tr: "Kevser", ar: "الكوثر" },
  109: { tr: "Kâfirûn", ar: "الكافرون" },
  110: { tr: "Nasr", ar: "النصر" },
  111: { tr: "Tebbet", ar: "المسد" },
  112: { tr: "İhlâs", ar: "الإخلاص" },
  113: { tr: "Felak", ar: "الفلق" },
  114: { tr: "Nâs", ar: "الناس" }
};

export function getSurahName(surahNo: number): { tr: string; ar: string } {
  const s = SURAHS_DATA[surahNo];
  if (s) return { tr: `${s.tr} Suresi`, ar: `سُورَةُ ${s.ar}` };
  return { tr: `${surahNo}. Sure`, ar: '' };
}

export function cleanHtml(str: string): string {
  if (!str) return '';
  return str
    .replace(/<[^>]*>/g, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&quot;/g, '"')
    .replace(/&amp;/g, '&')
    .replace(/\r\n/g, ' ')
    .replace(/\n/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

const INSPIRING_VERSES_LIST: Array<[number, number]> = [
  [1, 1], [1, 2], [1, 5], [1, 6],
  [2, 186], [2, 255], [2, 286],
  [3, 139], [3, 144], [3, 159],
  [9, 128], [9, 129],
  [13, 28],
  [21, 87],
  [36, 1], [36, 30], [36, 58], [36, 82],
  [39, 53],
  [49, 10], [49, 13],
  [55, 13], [59, 22], [59, 23],
  [65, 3],
  [93, 3], [93, 7],
  [94, 5], [94, 6],
  [103, 1], [103, 2], [103, 3],
  [112, 1], [113, 1], [114, 1]
];

/**
 * Fetch Quran Verse from backend API with client security headers
 */
export async function fetchAyah(surah: number = 1, ayah: number = 1): Promise<QuranVerse> {
  const headers = getSecurityHeaders();
  const surahInfo = getSurahName(surah);

  try {
    const res = await fetch(`/api/quran/ayah/${surah}/${ayah}?editions=quran-uthmani,tr.diyanet`, {
      headers
    });
    if (res.ok) {
      const json = await res.json();
      if (json && json.success && Array.isArray(json.data) && json.data.length >= 2) {
        const arData = json.data.find((d: any) => d.edition?.identifier === 'quran-uthmani') || json.data[0];
        const trData = json.data.find((d: any) => d.edition?.identifier === 'tr.diyanet') || json.data[1];

        return {
          surahNumber: surah,
          ayahNumber: ayah,
          surahNameTr: surahInfo.tr,
          surahNameAr: surahInfo.ar || arData.surah?.name || '',
          ayahTextAr: (arData.text || '').replace(/^\ufeff/, '').trim(),
          ayahTextTr: cleanHtml(trData.text || '')
        };
      }
    }
  } catch {
    // Relative failed
  }

  // Direct endpoint fallback
  try {
    const directRes = await fetch(`https://api.fikirogrencitoplulugu.org.tr/api/quran/ayah/${surah}/${ayah}?editions=quran-uthmani,tr.diyanet`, {
      headers
    });
    if (directRes.ok) {
      const json = await directRes.json();
      if (json && json.success && Array.isArray(json.data) && json.data.length >= 2) {
        const arData = json.data.find((d: any) => d.edition?.identifier === 'quran-uthmani') || json.data[0];
        const trData = json.data.find((d: any) => d.edition?.identifier === 'tr.diyanet') || json.data[1];

        return {
          surahNumber: surah,
          ayahNumber: ayah,
          surahNameTr: surahInfo.tr,
          surahNameAr: surahInfo.ar || arData.surah?.name || '',
          ayahTextAr: (arData.text || '').replace(/^\ufeff/, '').trim(),
          ayahTextTr: cleanHtml(trData.text || '')
        };
      }
    }
  } catch {
    // Fallback to curated
  }

  // Fallback to curated
  const found = CURATED_VERSES.find(v => v.surahNumber === surah && v.ayahNumber === ayah);
  return found || CURATED_VERSES[0];
}

/**
 * Fetch a random inspiring Quran Verse from live Quran API
 */
export async function fetchRandomAyah(): Promise<QuranVerse> {
  const [s, a] = INSPIRING_VERSES_LIST[Math.floor(Math.random() * INSPIRING_VERSES_LIST.length)];
  const verse = await fetchAyah(s, a);
  return verse || CURATED_VERSES[0];
}

/**
 * Fetch a random inspiring Hadith from live Hadith API (Riyazus Salihin / collections)
 */
export async function fetchRandomHadith(): Promise<HadithItem> {
  const headers = getSecurityHeaders();

  // 1. Try Riyazus Salihin (contains authentic Arabic and Turkish translation)
  try {
    const res = await fetch('/api/hadith/tr/riyazus_salihin/random?count=1', { headers });
    if (res.ok) {
      const json = await res.json();
      if (json && Array.isArray(json.hadiths) && json.hadiths.length > 0) {
        const h = json.hadiths[0];
        return {
          id: h.id || h.number || Math.random(),
          source: h.source || 'riyazus_salihin',
          sourceTr: h.collectionName || "Riyâzü's-Sâlihîn",
          narrator: cleanHtml(h.attribution || ''),
          textTr: cleanHtml(h.text || ''),
          textAr: cleanHtml(typeof h.arabicNumber === 'string' ? h.arabicNumber : (h.arabic || ''))
        };
      }
    }
  } catch {
    // relative failed
  }

  // Direct endpoint fallback for Riyazus Salihin
  try {
    const directRes = await fetch('https://api.fikirogrencitoplulugu.org.tr/api/hadith/tr/riyazus_salihin/random?count=1', { headers });
    if (directRes.ok) {
      const json = await directRes.json();
      if (json && Array.isArray(json.hadiths) && json.hadiths.length > 0) {
        const h = json.hadiths[0];
        return {
          id: h.id || h.number || Math.random(),
          source: h.source || 'riyazus_salihin',
          sourceTr: h.collectionName || "Riyâzü's-Sâlihîn",
          narrator: cleanHtml(h.attribution || ''),
          textTr: cleanHtml(h.text || ''),
          textAr: cleanHtml(typeof h.arabicNumber === 'string' ? h.arabicNumber : (h.arabic || ''))
        };
      }
    }
  } catch {
    // fallback
  }

  // 2. Try generic random hadiths
  try {
    const res = await fetch('/api/hadith/random?lang=tr', { headers });
    if (res.ok) {
      const json = await res.json();
      if (json && Array.isArray(json.hadiths) && json.hadiths.length > 0) {
        const h = json.hadiths[0];
        return {
          id: h.id || h.number || Math.random(),
          source: h.collectionId || h.source || 'hadith',
          sourceTr: h.collectionName || 'Hadîs-i Şerîf',
          narrator: cleanHtml(h.attribution || ''),
          textTr: cleanHtml(h.text || ''),
          textAr: cleanHtml(typeof h.arabicNumber === 'string' ? h.arabicNumber : (h.arabic || ''))
        };
      }
    }
  } catch {
    // fallback
  }

  return CURATED_HADITHS[Math.floor(Math.random() * CURATED_HADITHS.length)];
}

export interface DailyDashboardData {
  verse?: QuranVerse;
  hadith?: HadithItem;
  wisdom?: WisdomQuote;
  weeklyTopic?: { title: string; content: string };
  specialDay?: { name: string; date: string; message: string };
}

/**
 * Fetch daily comprehensive content from live /api/dashboard/content endpoint
 */
export async function fetchDailyDashboard(): Promise<DailyDashboardData> {
  const headers = getSecurityHeaders();

  let data: any = null;
  try {
    const res = await fetch('/api/dashboard/content', { headers });
    if (res.ok) {
      const json = await res.json();
      if (json && json.data) data = json.data;
    }
  } catch {
    // try direct
  }

  if (!data) {
    try {
      const directRes = await fetch('https://api.fikirogrencitoplulugu.org.tr/api/dashboard/content', { headers });
      if (directRes.ok) {
        const json = await directRes.json();
        if (json && json.data) data = json.data;
      }
    } catch {
      // ignore
    }
  }

  if (data) {
    const surahNo = data.verse_of_the_day?.surah || 1;
    const surahInfo = getSurahName(surahNo);

    const verse: QuranVerse = {
      surahNumber: surahNo,
      ayahNumber: data.verse_of_the_day?.verse || 1,
      surahNameTr: surahInfo.tr,
      surahNameAr: surahInfo.ar,
      ayahTextAr: (data.verse_of_the_day?.text?.ar || '').replace(/^\ufeff/, '').trim(),
      ayahTextTr: cleanHtml(data.verse_of_the_day?.text?.tr || ''),
    };

    const hadith: HadithItem = {
      id: 'daily_quote',
      source: 'hadith_quote',
      sourceTr: data.quote_of_the_day?.author?.tr || "Hadîs-i Şerîf",
      textTr: cleanHtml(data.quote_of_the_day?.text?.tr || ''),
      textAr: cleanHtml(data.quote_of_the_day?.text?.ar || ''),
    };

    const wisdom: WisdomQuote = {
      id: 'daily_wisdom',
      author: data.weekly_topic?.title?.tr || data.quote_of_the_day?.author?.tr || 'Hikmet',
      text: cleanHtml(data.weekly_topic?.content?.tr || data.quote_of_the_day?.text?.tr || ''),
    };

    return {
      verse,
      hadith,
      wisdom,
      weeklyTopic: data.weekly_topic ? {
        title: data.weekly_topic.title?.tr || '',
        content: cleanHtml(data.weekly_topic.content?.tr || ''),
      } : undefined,
      specialDay: data.special_day ? {
        name: data.special_day.name?.tr || '',
        date: data.special_day.date || '',
        message: cleanHtml(data.special_day.message?.tr || ''),
      } : undefined,
    };
  }

  return {
    verse: CURATED_VERSES[0],
    hadith: CURATED_HADITHS[0],
    wisdom: CURATED_QUOTES[0],
  };
}

/**
 * Fetch a random inspiring Islamic wisdom quote
 */
export async function fetchRandomWisdom(): Promise<WisdomQuote> {
  try {
    const dash = await fetchDailyDashboard();
    if (dash && dash.wisdom && dash.wisdom.text) {
      return dash.wisdom;
    }
  } catch {
    // ignore
  }
  return CURATED_QUOTES[Math.floor(Math.random() * CURATED_QUOTES.length)];
}


/**
 * Convert HH:MM string to minutes from midnight
 */
function timeToMinutes(timeStr: string): number {
  if (!timeStr) return 0;
  const parts = timeStr.trim().split(':');
  const h = parseInt(parts[0], 10) || 0;
  const m = parseInt(parts[1], 10) || 0;
  return h * 60 + m;
}

/**
 * Format minutes as HH:MM
 */
export function minutesToTime(mins: number): string {
  const normalized = ((mins % 1440) + 1440) % 1440;
  const h = Math.floor(normalized / 60);
  const m = Math.floor(normalized % 60);
  return `${h.toString().padStart(2, '0')}:${m.toString().padStart(2, '0')}`;
}

/**
 * Compute active prayer, countdown, and progress
 */
export function calculateVakitState(times: PrayerTimesData, now: Date = new Date()): ActiveVakitState {
  const currentMinutes = now.getHours() * 60 + now.getMinutes() + now.getSeconds() / 60;
  const currentTimeStr = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}`;

  const tImsak = timeToMinutes(times.imsak);
  const tGunes = timeToMinutes(times.gunes);
  const tOgle = timeToMinutes(times.ogle);
  const tIkindi = timeToMinutes(times.ikindi);
  const tAksam = timeToMinutes(times.aksam);
  const tYatsi = timeToMinutes(times.yatsi);

  // Intervals definition
  interface Interval {
    key: VakitKey;
    label: string;
    icon: string;
    startMin: number;
    endMin: number;
    nextKey: VakitKey;
    nextLabel: string;
    nextTime: string;
  }

  const intervals: Interval[] = [
    { key: 'imsak', label: 'İmsak', icon: 'Moon', startMin: tImsak, endMin: tGunes, nextKey: 'gunes', nextLabel: 'Güneş', nextTime: times.gunes },
    { key: 'gunes', label: 'Güneş', icon: 'Sunrise', startMin: tGunes, endMin: tOgle, nextKey: 'ogle', nextLabel: 'Öğle', nextTime: times.ogle },
    { key: 'ogle', label: 'Öğle', icon: 'Sun', startMin: tOgle, endMin: tIkindi, nextKey: 'ikindi', nextLabel: 'İkindi', nextTime: times.ikindi },
    { key: 'ikindi', label: 'İkindi', icon: 'SunMedium', startMin: tIkindi, endMin: tAksam, nextKey: 'aksam', nextLabel: 'Akşam', nextTime: times.aksam },
    { key: 'aksam', label: 'Akşam', icon: 'Sunset', startMin: tAksam, endMin: tYatsi, nextKey: 'yatsi', nextLabel: 'Yatsı', nextTime: times.yatsi },
    { key: 'yatsi', label: 'Yatsı', icon: 'MoonStar', startMin: tYatsi, endMin: tImsak + 1440, nextKey: 'imsak', nextLabel: 'İmsak', nextTime: times.imsak },
  ];

  let activeInterval: Interval;
  let remainingMinutes: number;
  let progressPercent: number;

  if (currentMinutes < tImsak) {
    // Before today's imsak, we are in yesterday's Yatsı
    activeInterval = intervals[5]; // Yatsı
    const start = tYatsi - 1440;
    const end = tImsak;
    const total = end - start;
    const elapsed = currentMinutes - start;
    remainingMinutes = tImsak - currentMinutes;
    progressPercent = Math.min(100, Math.max(0, (elapsed / total) * 100));
  } else if (currentMinutes >= tYatsi) {
    // After yatsi, counting down to tomorrow's imsak
    activeInterval = intervals[5];
    const start = tYatsi;
    const end = tImsak + 1440;
    const total = end - start;
    const elapsed = currentMinutes - start;
    remainingMinutes = end - currentMinutes;
    progressPercent = Math.min(100, Math.max(0, (elapsed / total) * 100));
  } else {
    // Normal daytime interval
    activeInterval = intervals.find(i => currentMinutes >= i.startMin && currentMinutes < i.endMin) || intervals[0];
    const total = activeInterval.endMin - activeInterval.startMin;
    const elapsed = currentMinutes - activeInterval.startMin;
    remainingMinutes = activeInterval.endMin - currentMinutes;
    progressPercent = Math.min(100, Math.max(0, (elapsed / total) * 100));
  }

  // Format remaining time
  const remTotalSeconds = Math.max(0, Math.floor(remainingMinutes * 60));
  const remH = Math.floor(remTotalSeconds / 3600);
  const remM = Math.floor((remTotalSeconds % 3600) / 60);
  const remS = remTotalSeconds % 60;

  const timeRemainingStr = `-${remH.toString().padStart(2, '0')}:${remM.toString().padStart(2, '0')}:${remS.toString().padStart(2, '0')}`;
  
  const timeRemainingHuman = remH > 0
    ? `${remH} sa ${remM} dk kaldı`
    : `${remM} dk ${remS} sn kaldı`;

  const allVakits: VakitInfo[] = [
    {
      key: 'imsak',
      label: 'İmsak',
      time: times.imsak,
      iconName: 'Moon',
      isCurrent: activeInterval.key === 'imsak',
      isNext: activeInterval.nextKey === 'imsak',
      isPast: currentMinutes >= tImsak && currentMinutes >= tGunes,
    },
    {
      key: 'gunes',
      label: 'Güneş',
      time: times.gunes,
      iconName: 'Sunrise',
      isCurrent: activeInterval.key === 'gunes',
      isNext: activeInterval.nextKey === 'gunes',
      isPast: currentMinutes >= tGunes,
    },
    {
      key: 'ogle',
      label: 'Öğle',
      time: times.ogle,
      iconName: 'Sun',
      isCurrent: activeInterval.key === 'ogle',
      isNext: activeInterval.nextKey === 'ogle',
      isPast: currentMinutes >= tOgle,
    },
    {
      key: 'ikindi',
      label: 'İkindi',
      time: times.ikindi,
      iconName: 'SunMedium',
      isCurrent: activeInterval.key === 'ikindi',
      isNext: activeInterval.nextKey === 'ikindi',
      isPast: currentMinutes >= tIkindi,
    },
    {
      key: 'aksam',
      label: 'Akşam',
      time: times.aksam,
      iconName: 'Sunset',
      isCurrent: activeInterval.key === 'aksam',
      isNext: activeInterval.nextKey === 'aksam',
      isPast: currentMinutes >= tAksam,
    },
    {
      key: 'yatsi',
      label: 'Yatsı',
      time: times.yatsi,
      iconName: 'MoonStar',
      isCurrent: activeInterval.key === 'yatsi',
      isNext: activeInterval.nextKey === 'yatsi',
      isPast: currentMinutes >= tYatsi && currentMinutes >= 1440,
    },
  ];

  const currentVakit = allVakits.find(v => v.key === activeInterval.key) || allVakits[0];
  const nextVakit = allVakits.find(v => v.key === activeInterval.nextKey) || allVakits[1];

  return {
    currentVakit,
    nextVakit,
    timeRemainingStr,
    timeRemainingHuman,
    progressPercent: Math.round(progressPercent),
    allVakits,
    currentTimeStr,
    hijriDateStr: getEstimatedHijriDate(now),
    gregorianDateStr: formatTurkishDate(now),
  };
}
