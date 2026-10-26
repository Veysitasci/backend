import unittest
import os
import sys

# Add project root's parent to path to make backend importable
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app import create_app

class TestPrerender(unittest.TestCase):
    def setUp(self):
        os.environ['FLASK_ENV'] = 'testing'
        self.app = create_app()
        self.client = self.app.test_client()

    def test_normal_user_gets_index(self):
        response = self.client.get('/', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        self.assertEqual(response.status_code, 200)
        print("\n[PASS] Normal user request routed successfully.")

    def test_bot_gets_prerendered_content(self):
        # 1. Test Googlebot on home page
        response = self.client.get('/', headers={'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Kuran API', response.data)
        self.assertIn(b'<title>', response.data)
        print("[PASS] Googlebot request successfully intercepted and home page prerendered.")

        # 2. Test Bingbot on doc page with English language request
        response = self.client.get('/doc?lang=en', headers={'User-Agent': 'Bingbot'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'API Documentation', response.data)
        self.assertIn(b'/quran/v2/languages', response.data)
        print("[PASS] Bingbot request for /doc?lang=en successfully intercepted and prerendered in English.")

        # 3. Test GPTBot on guidelines page with Arabic language request
        response = self.client.get('/guidelines?lang=ar', headers={'User-Agent': 'GPTBot'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'\xd8\xa5\xd8\xb1\xd8\xb4\xd8\xa7\xd9\x85\xd8\xa7\xd8\xaa', response.data or b'') # Check for Arabic guidelines string (إرشادات) or layout
        self.assertIn(b'dir="rtl"', response.data)
        print("[PASS] GPTBot request for /guidelines?lang=ar successfully intercepted and prerendered in Arabic (RTL).")

if __name__ == '__main__':
    unittest.main()
