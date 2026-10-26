import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const srcDist = path.resolve(__dirname, '../dist');
const targetPortal = path.resolve(__dirname, '../../app_portal');

if (!fs.existsSync(srcDist)) {
  console.error('❌ dist klasörü bulunamadı. Lütfen önce build çalıştırın.');
  process.exit(1);
}

// app_portal hedef dizinini oluştur ve dosyaları kopyala
fs.mkdirSync(targetPortal, { recursive: true });
fs.cpSync(srcDist, targetPortal, { recursive: true });

console.log(`✅ [PORTAL SYNC] app_showcase derleme çıktıları başarıyla kopyalandı:\n   -> Kaynak: ${srcDist}\n   -> Hedef:  ${targetPortal}`);
