"""Posta kendi alan adımızdan (Resend) gidiyor mu, sorun olursa Gmail yoluna düşüyor mu?"""
import os
import sys
import unittest
from unittest import mock

import requests

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.services import email_service
from backend.services.mail_brand import DOLUNAY, FIKIR, use_brand

RESEND = 'https://api.resend.com/emails'
GMAIL = 'https://script.example.test/exec'
ENV = {
    'RESEND_API_KEY': 're_sahte', 'RESEND_FROM_ADDRESS': '', 'MAIL_SENDER_NAME': '', 'MAIL_REPLY_TO': '',
    'GAS_MAIL_WEBHOOK_URL': GMAIL, 'GAS_MAIL_SECRET': 'x',
}


def answer(status, body):
    response = mock.Mock(status_code=status, ok=status < 400, text=str(body))
    response.json.return_value = body
    return response


class TestResendMail(unittest.TestCase):
    def send(self, resend, env=None, **kwargs):
        """resend: Resend'in sırayla vereceği yanıtlar. (sonuç, çağrılar) döner."""
        calls, queue = [], list(resend)

        def post(url, **options):
            calls.append((url, options))
            if url == GMAIL:
                return answer(200, {'ok': True})
            result = queue.pop(0)
            if isinstance(result, Exception):
                raise result
            return result

        with mock.patch.dict(os.environ, {**ENV, **(env or {})}), \
                mock.patch.object(email_service.requests, 'post', post), \
                mock.patch.object(email_service, 'log_mail') as log:
            sent = email_service.send_email_via_smtp('a@example.test', 'Konu', '<p>Merhaba</p>', **kwargs)
        self.assertNotIn('re_sahte', str(log.call_args_list))
        return sent, calls

    def test_sends_from_our_domain(self):
        with use_brand(DOLUNAY):
            sent, calls = self.send([answer(200, {'id': '1'})], user_id=7, inline_images={'avatar': (b'x', 'image/png')})
        self.assertTrue(sent)
        self.assertEqual([url for url, _ in calls], [RESEND])
        body, headers = calls[0][1]['json'], calls[0][1]['headers']
        self.assertEqual(headers['Authorization'], 'Bearer re_sahte')
        self.assertEqual(body['from'], 'Dolunay Digital <destek@dolunaydigital.com>')
        self.assertEqual(body['to'], ['a@example.test'])
        self.assertIn('Merhaba', body['text'])
        self.assertIn('/api/unsubscribe?token=', body['headers']['List-Unsubscribe'])
        self.assertEqual(body['attachments'][0]['content_id'], 'avatar')
        self.assertEqual(body['attachments'][0]['content'], 'eA==')

    def test_community_mail_has_its_own_sender_name(self):
        with use_brand(FIKIR):
            _, calls = self.send([answer(200, {'id': '1'})])
        self.assertEqual(calls[0][1]['json']['from'], 'FİKİR Topluluğu <destek@dolunaydigital.com>')

    def test_rejected_mail_goes_through_gmail(self):
        for status in (401, 403, 422, 429):
            sent, calls = self.send([answer(status, {'message': 'olmadı'})])
            self.assertTrue(sent)
            self.assertEqual([url for url, _ in calls], [RESEND, GMAIL], status)

    def test_retry_uses_the_same_id_so_mail_is_not_doubled(self):
        for first in (requests.ConnectionError(), requests.Timeout(), answer(500, {})):
            sent, calls = self.send([first, answer(200, {'id': '1'})])
            self.assertTrue(sent)
            self.assertEqual([url for url, _ in calls], [RESEND, RESEND])
            self.assertEqual(calls[0][1]['headers']['Idempotency-Key'], calls[1][1]['headers']['Idempotency-Key'])

    def test_without_key_nothing_changes(self):
        sent, calls = self.send([], env={'RESEND_API_KEY': ''})
        self.assertTrue(sent)
        self.assertEqual([url for url, _ in calls], [GMAIL])


if __name__ == '__main__':
    unittest.main()
