"""Bottaki bütün butonlara basar: her biri çalışıyor, sade ve Telegram sınırlarına uygun mu?"""
import importlib
import json
import os
import re
import sys
import unicodedata
import unittest
from unittest import mock

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in (BACKEND_DIR, os.path.join(BACKEND_DIR, 'scripts')):
    if path not in sys.path:
        sys.path.insert(0, path)

import telegram_bot_texts as profile

CHAT = 42
ENV = {'TELEGRAM_BOT_TOKEN': '123:sahte', 'PORTAL_URL': 'https://site.example.test', 'APP_SECRET_KEY': 'yalnizca-test'}


class FakeBackend:
    def __init__(self, linked):
        self.linked = linked
        self.perms = {'telegram_city': 'Elazığ', 'notify_daily_verse': True}

    def __call__(self, endpoint, method='POST', data=None):
        if endpoint.endswith(('/telegram/profile', '/telegram-profile')):
            if not self.linked:
                return {'success': False}
            return {'success': True, 'user': {'username': 'a_b*c', 'points': 5, 'api_permissions': self.perms}}
        if endpoint.endswith('/settings/update'):
            self.perms.update(data)
            return {'success': self.linked}
        if 'daily-verse' in endpoint:
            return {'success': True, 'surah_no': 2, 'ayah_no': 286, 'arabic_text': 'ا', 'translation': 'meal_[*'}
        if '/quran/surah/' in endpoint:
            return {'success': True, 'surah': {'preview_verses': [{'verse_number': 1, 'text': 'meal'}]}}
        if '/search?' in endpoint:
            return {'success': True, 'data': [{'surah_number': 2, 'numberInSurah': 105, 'text': 'rahmet ' * 40}]}
        if '/quran/v2/' in endpoint:
            return {'success': True, 'data': {'ayah': {'text': 'ayet'}}}
        if 'prayer/times' in endpoint:
            return {'success': True, 'city': 'Elazığ', 'country': 'Türkiye', 'times': dict.fromkeys(
                ('imsak', 'gunes', 'ogle', 'ikindi', 'aksam', 'yatsi'), '05:00')}
        if 'search-city' in endpoint:
            return {'results': [{'name': 'Bafra', 'country': 'Türkiye', 'latitude': 41.5, 'longitude': 35.9}]}
        if 'hadith/random' in endpoint:
            return {'hadiths': [{'text': 'hadis', 'collectionName': 'Buhari', 'reference': '1'}]}
        return {'success': True}


class TestTelegramBotMenu(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with mock.patch.dict(os.environ, ENV), mock.patch.object(sys, 'platform', 'linux'):
            sys.modules.pop('quran_telegram_bot', None)
            cls.bot = importlib.import_module('quran_telegram_bot')

    def start(self, linked=False, lang='tr', refuse_markdown=False):
        """Botu sahte Telegram ve sahte backend ile çalıştırır; giden istekler self.sent içinde birikir."""
        self.sent = []

        def telegram(method, data=None, timeout=35):
            self.sent.append((method, data or {}))
            if refuse_markdown and (data or {}).get('parse_mode'):
                return {'ok': False, 'description': "Bad Request: can't parse entities"}
            return {'ok': True, 'result': {}}

        self.backend = FakeBackend(linked)
        self.bot.USER_STATE.clear()
        self.bot.CITY_SEARCH_CACHE.clear()
        for name, value in {
            'tg_request': telegram, 'backend_api': self.backend, '_save_user_settings': lambda: None,
            'USER_SETTINGS_CACHE': {str(CHAT): {'lang': lang}},
        }.items():
            patch = mock.patch.object(self.bot, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def say(self, text):
        self.sent.clear()
        self.bot.process_update({'message': {'chat': {'id': CHAT}, 'from': {'first_name': 'Ali_'}, 'text': text}})
        return self.screens()

    def press(self, data):
        self.sent.clear()
        self.bot.process_update({'callback_query': {
            'id': '1', 'data': data, 'from': {'first_name': 'Ali'}, 'message': {'chat': {'id': CHAT}, 'message_id': 7}}})
        return self.screens()

    def screens(self):
        return [d for m, d in self.sent if m in ('sendMessage', 'editMessageText')]

    def check(self, screen, source):
        text = screen['text']
        self.assertLessEqual(len(text), 4096, source)
        plain = re.sub(r'\\[_*`\[]', '', text)
        for sign in '*_`':
            self.assertEqual(plain.count(sign) % 2, 0, (source, text))
        rows = (screen.get('reply_markup') or {}).get('inline_keyboard') or []
        self.assertTrue(rows, (source, 'çıkış butonu yok'))
        self.assertLessEqual(len(rows), 8, source)
        for row in rows:
            self.assertTrue(1 <= len(row) <= 3, source)
            for button in row:
                self.assertLessEqual(len(button['text']), 40, source)
                self.assertNotRegex(button['text'], r'(?i)modal|mp3|f[iİ]k[iİ]r')
                self.assertFalse([c for c in button['text'] if unicodedata.category(c) == 'So' and c != '✓'], button)
                self.assertLessEqual(len(button.get('callback_data', '').encode()), 64)
                self.assertEqual(len({'callback_data', 'web_app', 'url'} & set(button)), 1, button)
        return [b['callback_data'] for row in rows for b in row if 'callback_data' in b]

    def test_every_button_leads_somewhere(self):
        for linked in (False, True):
            for lang in ('tr', 'en', 'ar', 'ru', 'fr', 'de'):
                with self.subTest(linked=linked, lang=lang):
                    self.start(linked, lang)
                    queue = [d for s in self.say('/start') for d in self.check(s, '/start')]
                    queue += ['cmd_bildirimler', 'cmd_unlink_confirm', 'cmd_yardim', 'notify_enable', 'notify_disable']
                    seen = set()
                    while queue:
                        data = queue.pop()
                        # Aynı türden yüzlerce buton var (114 sure, 6236 ayet): türün ilk birkaçı yeter
                        kind = re.sub(r'\d+', 'N', data)
                        if data in seen or sum(re.sub(r'\d+', 'N', x) == kind for x in seen) >= 12:
                            continue
                        seen.add(data)
                        self.bot.USER_SETTINGS_CACHE[str(CHAT)]['lang'] = lang
                        shown = self.press(data)
                        if data.startswith('play_'):
                            self.assertIn('sendAudio', [m for m, _ in self.sent], data)
                            continue
                        self.assertEqual(len(shown), 1, data)
                        queue += self.check(shown[0], data)
                    self.assertGreater(len(seen), 60)

    def test_typed_answers(self):
        self.start()
        self.press('cmd_ara')
        self.assertIn('2:105', self.say('rahmet')[0]['text'])
        self.press('cmd_search_city_prompt')
        self.assertIn('Bafra', str(self.say('bafra')[0]['reply_markup']))
        self.assertIn('05:00', self.press('select_city_0')[0]['text'])
        self.assertIn('Bakara, 255', self.say('2:255')[0]['text'])
        self.assertIn('36', self.say('Yasin')[0]['text'])
        # Yazı beklerken başka butona basılırsa sonraki mesaj arama sayılmaz
        self.press('cmd_ara')
        self.press('cmd_start')
        self.assertIn('36', self.say('Yasin')[0]['text'])

    def test_city_is_asked_not_assumed(self):
        self.start()
        self.assertIn('quick_city_istanbul', str(self.press('cmd_namaz_vakitleri')))

    def test_toggle_changes_the_setting(self):
        self.start(linked=True)
        self.assertIn('Günlük Ayet: Kapalı', str(self.press('toggle_notify_verse')))
        self.assertFalse(self.backend.perms['notify_daily_verse'])

    def test_message_survives_broken_formatting(self):
        self.start(refuse_markdown=True)
        self.say('/start')
        self.assertNotIn('parse_mode', self.sent[-1][1])


class TestTelegramBotProfile(unittest.TestCase):
    def test_texts_fit_telegram_limits(self):
        for lang, about in profile.ABOUT.items():
            self.assertLessEqual(len(about['short']), 120, lang)
            self.assertLessEqual(len(about['long']), 512, lang)
            self.assertLessEqual(len(profile.LABELS[lang]['bot_title']), 64, lang)
            self.assertEqual(set(profile.LABELS[lang]), set(profile.LABELS['tr']), lang)

    def test_profile_is_sent_once(self):
        saved, uploads = {}, []

        def telegram(method, data=None, timeout=35):
            data = dict(data or {})
            lang = data.pop('language_code', '')
            if method == 'getMe':
                return {'ok': True, 'result': {'id': 9}}
            if method == 'getUserProfilePhotos':
                return {'ok': True, 'result': {'total_count': len(uploads)}}
            field = re.sub('^(get|set)My', '', method)
            if method.startswith('set'):
                saved[field, lang] = data
                changes.append(method)
                return {'ok': True, 'result': True}
            empty = {} if field != 'Commands' else {'commands': []}
            value = saved.get((field, lang), empty)
            return {'ok': True, 'result': value['commands'] if field == 'Commands' else value}

        def upload(method, path, field, params, timeout, content_type):
            uploads.append((method, content_type, json.loads(params['photo'])['photo'], field))
            return {'ok': True}

        changes = []
        self.assertTrue(profile.apply_profile(telegram, upload))
        self.assertEqual(uploads, [('setMyProfilePhoto', 'image/jpeg', 'attach://logo', 'logo')])
        self.assertEqual(len(changes), 4 * (len(profile.ABOUT) + 1))
        self.assertIn('Dolunay', saved['Name', '']['name'])

        changes.clear()
        profile.apply_profile(telegram, upload)
        self.assertEqual((changes, len(uploads)), ([], 1))


if __name__ == '__main__':
    unittest.main()
