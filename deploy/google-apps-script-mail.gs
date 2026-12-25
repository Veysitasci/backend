/**
 * FİKİR Backend — $0 Google Apps Script HTTPS Mail Bridge
 *
 * Kurulum (2 dakika, domain/kart gerekmez, günde 100 e-posta, %100 Gmail SPF/DKIM):
 * 1. https://script.google.com adresine Gmail hesabınızla girin -> "Yeni proje"
 * 2. Bu kodun tamamını yapıştırın, MAIL_SECRET değerini güçlü bir şifreyle değiştirin.
 * 3. Sağ üst "Dağıt (Deploy)" -> "Yeni dağıtım (New deployment)" -> Tür: "Web uygulaması (Web app)"
 *    - Yürütme kimliği (Execute as): Ben (Me)
 *    - Erişimi olanlar (Who has access): Herkes (Anyone)
 * 4. "Dağıt (Deploy)" deyip izinleri onaylayın, çıkan Web App URL'sini kopyalayın.
 * 5. Render -> Environment'a şu iki değişkeni ekleyin:
 *    - GAS_MAIL_WEBHOOK_URL = https://script.google.com/macros/s/.../exec
 *    - GAS_MAIL_SECRET      = <aynı MAIL_SECRET değeri>
 */

const MAIL_SECRET = 'BURAYA_GUCLU_BIR_SIFRE_YAZIN';

function doPost(e) {
  try {
    const raw = (e && e.postData && e.postData.contents) ? e.postData.contents : '{}';
    const body = JSON.parse(raw);
    const expectedSecret = PropertiesService.getScriptProperties().getProperty('MAIL_SECRET') || MAIL_SECRET;

    if (!expectedSecret || body.secret !== expectedSecret) {
      return _json({ ok: false, error: 'Unauthorized' });
    }
    if (!body.to || !body.subject) {
      return _json({ ok: false, error: 'Missing required fields: to, subject' });
    }

    const options = {
      htmlBody: body.html || '',
      name: body.senderName || 'FİKİR Öğrenci Topluluğu',
    };

    if (body.replyTo) {
      options.replyTo = body.replyTo;
    }

    if (body.inlineImages && typeof body.inlineImages === 'object') {
      const inline = {};
      Object.keys(body.inlineImages).forEach(function (cid) {
        const item = body.inlineImages[cid];
        if (item && item.data) {
          const bytes = Utilities.base64Decode(item.data);
          inline[cid] = Utilities.newBlob(bytes, item.mimeType || 'image/jpeg', cid + '.jpg');
        }
      });
      if (Object.keys(inline).length > 0) {
        options.inlineImages = inline;
      }
    }

    MailApp.sendEmail(body.to, body.subject, body.text || ' ', options);

    return _json({
      ok: true,
      remainingQuota: MailApp.getRemainingDailyQuota(),
    });
  } catch (err) {
    return _json({ ok: false, error: String(err) });
  }
}

function doGet() {
  return _json({
    ok: true,
    service: 'FIKIR-GAS-Mail-Bridge',
    remainingQuota: MailApp.getRemainingDailyQuota(),
  });
}

function _json(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}
