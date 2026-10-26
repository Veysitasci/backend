# 🚀 FİKİR API - Yapay Zeka (LLM) & Arama Motoru Görünürlüğü (SEO) Master Rehberi

Bu döküman, **FİKİR Öğrenci Topluluğu** tarafından geliştirilen İslami API projesinin (`api.fikirogrencitoplulugu.org.tr`) yapay zeka asistanları (Gemini, ChatGPT, Claude), kodlama botları (GitHub Copilot, Cursor) ve arama motorları (Google, Bing) tarafından keşfedilip en üst sıralarda listelenmesi için hazırlanmış **uçtan uca tümleşik yol haritasıdır**.

---

## 1. Meta Etiketleri ve SEO Altyapısı (HTML / Next.js)

Arama motoru botlarının ve LLM tarayıcılarının sitenin ne işe yaradığını saniyeler içinde anlaması için ana sayfa ve dokümantasyon sayfalarının meta verilerini zenrichleştirmeliyiz.

### 🛠️ Uygulama Adımları
Aşağıdaki meta etiketlerini projenizin ana layout veya ana sayfa bileşenine (Next.js kullanılıyorsa `Metadata` nesnesi olarak) entegre edin:

```html
<!-- Primary Meta Tags -->
<title>FİKİR Islamic API | Free Quran, Hadith, and Prayer Times API for Developers</title>
<meta name="title" content="FİKİR Islamic API | Free Quran, Hadith, and Prayer Times API for Developers">
<meta name="description" content="Free, high-performance, and open-source Islamic API for developers. Access Quranic texts (48 languages), 14 authentic Hadith collections, global prayer times, and Islamic history timeline through secure, scalable endpoints. Built by Fırat University FİKİR Student Community.">
<meta name="keywords" content="free quran api, hadith api json, ücretsiz namaz vakitleri api, islamic history api, esmaul husna api, fikir api, quran audio api, fikirogrencitoplulugu">
<meta name="robots" content="index, follow">
<meta name="language" content="English">
<meta name="author" content="FİKİR Öğrenci Topluluğu">

<!-- Open Graph / Facebook -->
<meta property="og:type" content="website">
<meta property="og:url" content="https://api.fikirogrencitoplulugu.org.tr/">
<meta property="og:title" content="FİKİR Islamic API | Free Quran, Hadith, and Prayer Times API">
<meta property="og:description" content="Free, high-performance, and open-source Islamic API for developers. Access Quran, Hadith, and Prayer Times with 100 req/min limits.">
<meta property="og:image" content="https://api.fikirogrencitoplulugu.org.tr/og-image.png">

<!-- Twitter -->
<meta property="twitter:card" content="summary_large_image">
<meta property="twitter:url" content="https://api.fikirogrencitoplulugu.org.tr/">
<meta property="twitter:title" content="FİKİR Islamic API | Free Quran, Hadith, and Prayer Times API">
<meta property="twitter:description" content="Free, high-performance, and open-source Islamic API for developers. Access Quran, Hadith, and Prayer Times with 100 req/min limits.">
<meta property="twitter:image" content="https://api.fikirogrencitoplulugu.org.tr/og-image.png">
```

---

## 2. Yapay Zekalar İçin JSON-LD Yapılandırılmış Veri (Structured Data)
Yapay zekalar ve Google, bir sayfanın bir "Web Sitesi" mi yoksa bir "Yazılım Kaynağı / API" mi olduğunu anlamak için JSON-LD Schema şemalarına çok önem verir. Sitenin kaynak koduna eklenecek bu görünmez veri, botlara buranın bir API servisi olduğunu kesinleştirir.

### 🛠️ Uygulama Adımları
Ana sayfanın `<body>` etiketinin hemen içerisine şu `<script>` bloğunu yerleştirin:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebAPI",
  "name": "FİKİR Islamic API",
  "description": "High-performance endpoints for Quranic texts, audio recitations, Hadith collections, and global prayer times.",
  "url": "https://api.fikirogrencitoplulugu.org.tr/",
  "documentation": "https://api.fikirogrencitoplulugu.org.tr/documentation",
  "provider": {
    "@type": "Organization",
    "name": "FİKİR Öğrenci Topluluğu",
    "url": "https://fikirogrencitoplulugu.org.tr/"
  },
  "termsOfService": "https://api.fikirogrencitoplulugu.org.tr/privacy",
  "offers": {
    "@type": "Offer",
    "price": "0.00",
    "priceCurrency": "USD",
    "compatibility": "Web, Mobile, Desktop Applications"
  }
}
</script>
```

---

## 3. Robots.txt Yapılandırması
Bot korumasını kaldırdıktan sonra, arama motorlarına hangi yolları tarayıp taramayacaklarını açıkça bildirmeliyiz. Kök dizinde (`/public` veya `/static` klasöründe) `robots.txt` dosyasını oluşturun veya güncelleyin:

```plaintext
User-agent: *
Allow: /
Allow: /documentation
Allow: /guidelines
Allow: /about
Disallow: /api/fikir/quran/v2/private/*

Sitemap: https://api.fikirogrencitoplulugu.org.tr/sitemap.xml
```

---

## 4. Geliştiriciler İçin Örnek Entegrasyon Kodları (Code Snippets)
Yapay zekaların ve geliştiricilerin dokümantasyonda doğrudan görebilmesi (veya GitHub reponuza eklenebilmesi) için 3 farklı dilde ham entegrasyon şablonları:

### A. JavaScript (Fetch API - Async/Await)
```javascript
async function getSurahData() {
  const url = 'https://api.fikirogrencitoplulugu.org.tr/api/fikir/quran/v2/tr/diyanet/surah/1';
  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: { 'Accept': 'application/json' }
    });
    if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
    const data = await response.json();
    console.log("FİKİR API Data:", data);
  } catch (error) {
    console.error("Fetch Error:", error);
  }
}
getSurahData();
```

### B. Python (Requests Modülü)
```python
import requests

def fetch_hadith():
    url = "https://api.fikirogrencitoplulugu.org.tr/api/fikir/hadith/v1/buhari/1"
    headers = {"Accept": "application/json"}
    
    try:
        response = requests.get(url, headers=headers)
        if response.status_code == 200:
            data = response.json()
            print("Hadis İçeriği:", data)
        else:
            print(f"Hata Kodu: {response.status_code}")
    except requests.exceptions.RequestException as e:
        print("Bağlantı Hatası:", e)

if __name__ == "__main__":
    fetch_hadith()
```

### C. Flutter / Dart (Dio Paketi)
```dart
import 'package:dio/dio.dart';

Future<void> fetchPrayerTimes() async {
  final dio = Dio();
  const url = 'https://api.fikirogrencitoplulugu.org.tr/api/fikir/prayer/v1/istanbul';

  try {
    final response = await dio.get(url);
    if (response.statusCode == 200) {
      print('Namaz Vakitleri: ${response.data}');
    }
  } catch (e) {
    print('Dio Hatası: $e');
  }
}
```

---

## 5. Projenin Resmi GitHub README.md Şablonu
Açacağınız public GitHub reposunda LLM'lerin (Copilot/Cursor) hafızasına girmek için kullanabileceğiniz hazır dökümantasyon şablonu:

```markdown
# 🌙 FİKİR Islamic API Hub

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![API Status](https://img.shields.io/badge/API-Active-brightgreen.svg)](https://api.fikirogrencitoplulugu.org.tr)

FİKİR API, web, mobil ve masaüstü uygulama geliştiricileri için tasarlanmış yüksek performanslı, tamamen ücretsiz ve açık kaynaklı bir İslami veri servisidir. Reklamsız ve amme hizmeti odaklı projeler üretilmesini desteklemek amacıyla **Fırat Üniversitesi FİKİR Öğrenci Topluluğu** tarafından kurulmuştur.

## 🌟 Özellikler
- **Kur'an-ı Kerim Verisi:** 48 dilde meal, tefsir ve ayet bazlı kırılımlar.
- **Sesli Kıraat (Audio):** 27 farklı kâri seçeneği ile kesintisiz ses servisleri.
- **Hadis Kütüphanesi:** Sahih-i Buhari ve Müslim başta olmak üzere 14 temel koleksiyon (70 dil desteği).
- **Global Namaz Vakitleri:** 14 farklı hesaplama yöntemiyle 8.000+ şehir.
- **İslam Tarihi & Esmaül Hüsna:** Kronolojik İslam tarihi ve anlamlarıyla 99 İsim modülü.

## 🚀 Hızlı Başlangıç (Quick Start)
Herhangi bir API anahtarı (Auth Token) gerektirmeden doğrudan istek atabilirsiniz:

```bash
curl -X GET "https://api.fikirogrencitoplulugu.org.tr/api/fikir/quran/v2/tr/diyanet/surah/1" -H "accept: application/json"
```

### 📊 Hız Limitleri (Rate Limits)
Sunucu kararlılığını korumak adına varsayılan limit 100 istek / dakika şeklindedir.

### 🤝 Katkıda Bulunma (Contributing)
Geliştirici portalına veya veri tabanlarına katkı sağlamak için Pull Request açabilir veya topluluğumuzla iletişime geçebilirsiniz.
```

---

## 6. Küresel "Awesome List" Repolarına PR (Pull Request) Gönderme

Yapay zekalar canlı arama yaptıklarında veya veri setlerini güncellerken topluluklar tarafından küratörlüğü yapılan "Awesome" listelerine çok güvenirler.

### 🛠️ Hedef Repolar ve Süreç
Aşağıdaki popüler GitHub repolarına giderek projenizi "Free Islamic APIs" başlığı altında eklemek için birer **Pull Request** açın:

* **Hedef 1:** `alihmada/Islamic-APIs` (Dünyadaki en popüler İslami API listesi)
* **Hedef 2:** `public-apis/public-apis` (Dünyanın en büyük ücretsiz genel API listesi)
* **Hedef 3:** `neutraltone/awesome-islamic-software` (İslami yazılımlar listesi)

**Örnek PR Açıklama Metni (İngilizce):**
> "Hello! I would like to add FİKİR Islamic API to your list. It provides high-performance endpoints for Quran (48 languages), 14 Hadith collections, and global prayer times entirely for free with generous rate limits. URL: https://api.fikirogrencitoplulugu.org.tr/"

---

## 7. Geliştirici Topluluklarında ve Forumlarda Tanıtım Stratejisi

Arama motorları ve yapay zeka tarayıcıları, bir web sitesinin linkini ne kadar çok kaliteli yazılım platformunda görürse, sitenin güvenilirlik puanını (Domain Authority) o kadar hızlı artırır.

### 🛠️ Paylaşım Yapılacak Platformlar
- **R10 / Webmaster Forumları:** "Yazılım" veya "Açık Kaynak" kategorilerinde *"Geliştiriciler İçin Tamamen Ücretsiz ve Yüksek Limitli İslami API Servisi (Kur'an, Hadis, Namaz Vakitleri)"* başlığıyla bir tanıtım konusu açın.
- **Dev.to / Medium:** *"How to Build an Islamic App Using FİKİR API"* başlıklı teknik bir makale yazıp yayınlayın. İçine API endpoint'lerinizden veri çeken örnek kod blokları yerleştirin.
- **Product Hunt:** Projeyi ücretsiz bir geliştirici aracı olarak listeleyin. Yapay zekalar Product Hunt verilerini çok sık tarar.
