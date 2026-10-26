# Gerekli İkon ve Görsel Dosyaları

Bu klasörde aşağıdaki dosyaların bulunması gerekiyor. Tüm PNG dosyaları `public/assets/` altında klasörlü tutulur.

## Temel İkonlar (Favicon varyasyonları)
- `favicon.ico` - 16x16, 32x32, 48x48 (multi-size ICO)
- `assets/icons/favicon/favicon-16x16.png` - 16x16 PNG
- `assets/icons/favicon/favicon-32x32.png` - 32x32 PNG
- `assets/icons/favicon/favicon-48x48.png` - 48x48 PNG
- `assets/icons/favicon/favicon.png` - kaynak PNG

## Android/Chrome İkonları
- `assets/icons/android/icon-72x72.png` - 72x72 PNG
- `assets/icons/android/icon-96x96.png` - 96x96 PNG
- `assets/icons/android/icon-128x128.png` - 128x128 PNG
- `assets/icons/android/icon-144x144.png` - 144x144 PNG
- `assets/icons/android/icon-152x152.png` - 152x152 PNG
- `assets/icons/android/icon-192x192.png` - 192x192 PNG (maskable)
- `assets/icons/android/icon-384x384.png` - 384x384 PNG
- `assets/icons/android/icon-512x512.png` - 512x512 PNG (maskable)

## Apple Touch İkonları
- `assets/icons/apple/apple-icon.png` - 180x180 PNG (varsayılan)
- `assets/icons/apple/apple-icon-57x57.png` - 57x57 PNG
- `assets/icons/apple/apple-icon-60x60.png` - 60x60 PNG
- `assets/icons/apple/apple-icon-72x72.png` - 72x72 PNG
- `assets/icons/apple/apple-icon-76x76.png` - 76x76 PNG
- `assets/icons/apple/apple-icon-114x114.png` - 114x114 PNG
- `assets/icons/apple/apple-icon-120x120.png` - 120x120 PNG
- `assets/icons/apple/apple-icon-144x144.png` - 144x144 PNG
- `assets/icons/apple/apple-icon-152x152.png` - 152x152 PNG
- `assets/icons/apple/apple-icon-180x180.png` - 180x180 PNG

## Microsoft Windows Tiles
- `assets/icons/microsoft/ms-icon-70x70.png` - 70x70 PNG
- `assets/icons/microsoft/ms-icon-144x144.png` - 144x144 PNG
- `assets/icons/microsoft/ms-icon-150x150.png` - 150x150 PNG
- `assets/icons/microsoft/ms-icon-310x310.png` - 310x310 PNG
- `assets/icons/microsoft/ms-icon-310x150.png` - 310x150 PNG (wide)

## Safari Pinned Tab
- `assets/icons/safari-pinned-tab.svg` - SVG monokrom ikon (#10b981 renginde)

## Sosyal Medya / Open Graph
- `assets/social/og-image.png` - 1200x630 PNG (Facebook, LinkedIn, Twitter için)
- `assets/social/twitter-image.png` - 1200x600 PNG (Twitter için opsiyonel)

## PWA Screenshots
- `assets/screenshots/screenshot-wide.png` - 1280x720 PNG (desktop view)
- `assets/screenshots/screenshot-narrow.png` - 750x1334 PNG (mobile view)

## Oluşturma Aracı Önerisi

```bash
# sharp npm paketi ile örnek komutlar:
npm install -g sharp-cli

# Tüm boyutları oluştur
sharp assets/icons/favicon/favicon.png --resize 16x16 -o assets/icons/favicon/favicon-16x16.png
sharp assets/icons/favicon/favicon.png --resize 32x32 -o assets/icons/favicon/favicon-32x32.png
# ... diğer boyutlar
```

## Önemli Notlar

1. **og-image.png** - Sosyal medyada paylaşım için kritik öneme sahip
2. **Maskable iconlar** (`assets/icons/android/icon-192x192.png`, `assets/icons/android/icon-512x512.png`) - Android'de adaptif şekiller için
3. **Safari pinned tab SVG** - Tek renkli ve sade olmalı
4. **Screenshots** - Gerçek uygulama ekran görüntüleri olmalı
