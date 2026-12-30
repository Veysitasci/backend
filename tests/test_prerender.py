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

    def test_everyone_is_sent_to_the_site(self):
        # Sayfalar artık sitede sunuluyor; botlar da tek adresi görmeli
        for agent in ('Mozilla/5.0 (Windows NT 10.0; Win64; x64)', 'Mozilla/5.0 (compatible; Googlebot/2.1)', 'Bingbot', 'GPTBot'):
            for path in ('/', '/doc?lang=en', '/guidelines?lang=ar'):
                response = self.client.get(path, headers={'User-Agent': agent})
                self.assertEqual(response.status_code, 302, (agent, path))
                self.assertEqual(response.location, 'https://api.dolunaydigital.com' + path)

if __name__ == '__main__':
    unittest.main()
