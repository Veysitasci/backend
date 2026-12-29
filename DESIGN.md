# FİKİR Backend: E-posta Tasarım Sistemi

Bütün e-postalar `services/email_templates.py` içindeki ortak bileşenleri kullanır.

## 1. Fikir

Bauhaus: temel şekil, düz renk, sola hizalı güçlü yazı. Her e-posta **siyah, beyaz ve tek bir vurgu rengi** kullanır.
Vurgu süs değildir; şekil ve renk birlikte e-postanın türünü söyler.

| Ton (`badge_tone`) | Şekil ve renk | Ne zaman |
|---|---|---|
| `brand`, `neutral` | Mavi zeminde beyaz daire (`#1D4FC4`) | Bilgi, onay, doğrulama kodu, rapor |
| `warning` | Sarı zeminde siyah üçgen (`#F7B600`) | Hatırlatma, erteleme, değişiklik |
| `danger` | Kırmızı zeminde beyaz kare (`#D4261C`) | İptal, kesinti, güvenlik uyarısı |

Vurgu rengi yalnızca üst banttaki karoda bulunur. Düğme, kutu ve tablolar siyah-beyaz kalır.

## 2. Renkler

| Ad | Değer | Kullanım |
|---|---|---|
| Ink | `#141414` | Üst bant, başlık, düğme, kalın çizgi |
| Paper | `#FFFFFF` | Kart |
| Canvas | `#EFEFED` | Dış zemin |
| Panel | `#F5F5F3` | Alıntı ve bilgi kutusu |
| Rule | `#DCDCD8` | Tablo satır ayracı |
| Text | `#3A3A38` | Gövde metni |
| Muted | `#666663` | Etiket, not, alt bilgi |

Metinlerin hepsi zeminiyle en az 4.5:1 kontrast sağlar. Koyu temada kart siyaha, üst bant beyaza döner.

## 3. Yazı

- Başlık, logo, düğme, kod: `'Avenir Next', Avenir, 'Century Gothic', 'Segoe UI', Roboto, Arial`
- Gövde: sistem yazı tipi, `16px`, satır aralığı `1.6`
- Başlık `32px` (telefonda `27px`), doğrulama kodu `44px` (telefonda `36px`), en küçük metin `13px`

## 4. Kurallar

- Köşe yuvarlama, gölge, degrade, emoji ve görsel dosyası yok. Şekiller CSS ile, Outlook masaüstünde VML ile çizilir.
- Genişlik en fazla `560px`. Düzen tablo ile kurulur, stiller satır içindedir; `flex`, `grid` ve SVG kullanılmaz.
- Kullanıcıdan gelen her metin `esc()` ile kaçırılır.
- Dikkat isteyen not siyah çerçeve, diğer notlar gri zemin alır.
- Bağlantılar çalışan bir sayfaya gitmelidir: portal için `_get_public_base_url()`, öğrenci sitesi için
  `student_site_action()` kullanılır. Site adresi (`STUDENT_SITE_URL`) tanımlı değilse düğme görünmez.
- Yeni bir e-posta eklenince `tests/test_email_templates.py` içindeki `collect()` işlevine de eklenir.
