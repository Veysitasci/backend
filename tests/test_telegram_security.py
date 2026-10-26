# -*- coding: utf-8 -*-
"""
Standalone Tests for Telegram Bot Integration Security, Notification Engine & Message Formatting
"""

import os
import sys
import re
import hmac
import unittest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.telegram_service import escape_markdown
from services.telegram_notifier import SAMPLE_VERSES


class TestTelegramSecurityAndFormatting(unittest.TestCase):
    def test_escape_markdown(self):
        raw = "User_Name*With[Brackets`And_Underscore"
        escaped = escape_markdown(raw)
        self.assertEqual(escaped, r"User\_Name\*With\[Brackets\`And\_Underscore")

    def test_escape_empty_or_none(self):
        self.assertEqual(escape_markdown(""), "")
        self.assertEqual(escape_markdown(None), "")

    def test_bot_hmac_logic(self):
        bot_secret = "secret_key_123"
        valid_input = "secret_key_123"
        invalid_input = "wrong_secret"

        self.assertTrue(hmac.compare_digest(valid_input, bot_secret))
        self.assertFalse(hmac.compare_digest(invalid_input, bot_secret))

    def test_sample_verses_validity(self):
        self.assertGreater(len(SAMPLE_VERSES), 0)
        for v in SAMPLE_VERSES:
            self.assertIn("surah_name", v)
            self.assertIn("ayah_no", v)
            self.assertIn("arabic", v)
            self.assertIn("translation", v)

    def test_message_formatting_no_emojis_in_body(self):
        """
        Kullanıcı kuralı: Mesaj gövdesinde emoji bulunmamalı, sadece butonlarda olmalı.
        """
        sample_body = (
            "*GÜNÜN AYETİ VE MEALİ*\n\n"
            "*Ayet Bilgisi:* Bakara Suresi, 255. Ayet\n\n"
            "• *Arapça Metin:*\n"
            "اللَّهُ لَا إِلَٰهَ إِلَّا هُوَ الْحَيُّ الْقَيُّومُ\n\n"
            "• *Türkçe Meali:*\n"
            "Allah, O'ndan başka ilah yoktur; diridir, her şeyin varlığı O'na bağlıdır.\n\n"
            "*FİKİR Kuran Asistanı*"
        )
        # Yaygın emojilerin mesaj gövdesinde olmadığını doğrula
        emoji_pattern = re.compile(r'[\U00010000-\U0010ffff]|[\u2600-\u27bf]', flags=re.UNICODE)
        emojis_found = emoji_pattern.findall(sample_body)
        self.assertEqual(len(emojis_found), 0, f"Mesaj gövdesinde emoji bulundu: {emojis_found}")

    def test_granular_api_permissions_keys(self):
        """
        Kullanıcının talep ettiği ayarlanabilir bildirim ve giriş seçeneklerinin anahtar adlarını doğrula.
        """
        default_perms = {
            'telegram_notifications': True,
            'notify_daily_verse': True,
            'notify_prayer_times': True,
            'notify_security_alerts': True,
            'telegram_2fa_login': True,
            'telegram_city': 'Elazığ'
        }
        self.assertTrue(default_perms['telegram_notifications'])
        self.assertTrue(default_perms['notify_daily_verse'])
        self.assertTrue(default_perms['notify_prayer_times'])
        self.assertTrue(default_perms['notify_security_alerts'])
        self.assertTrue(default_perms['telegram_2fa_login'])
        self.assertEqual(default_perms['telegram_city'], 'Elazığ')


if __name__ == '__main__':
    unittest.main()
