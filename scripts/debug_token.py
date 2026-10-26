import os
import sys

# Backend dizinine geç
backend_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(backend_dir)
sys.path.insert(0, backend_dir)

from dotenv import load_dotenv
load_dotenv(os.path.join(backend_dir, '.env'))

from utils.app_token import APP_SECRET_KEY, APP_VERSION

print(f"SECRET: {APP_SECRET_KEY}")
print(f"VERSION: {APP_VERSION}")
