# -*- coding: utf-8 -*-
"""
Vercel Python Serverless WSGI Entrypoint
Exposes the Flask `app` object for `@vercel/python`.
"""
import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
PARENT_DIR = ROOT_DIR.parent
for p in (str(PARENT_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("VERCEL", "1")
os.environ.setdefault("FLASK_ENV", "production")

from app import app  # noqa: E402, F401
