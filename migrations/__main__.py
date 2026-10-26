#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🔧 Simple Migration Runner - Backend Root'dan çalıştırın!
Kullanım: python -m migrations.upgrade_user_session_device_detection
"""

import os
import sys

# Make sure we're using the backend directory
if __name__ == '__main__':
    # Get the directory where this script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.dirname(script_dir)  # migrations/ -> backend/
    
    # Add to Python path
    if backend_dir not in sys.path:
        sys.path.insert(0, backend_dir)
    
    # Change to backend directory for relative imports to work
    os.chdir(backend_dir)
    
    print(f"📂 Working Directory: {os.getcwd()}")
    print(f"🐍 Python Path: {sys.path[:3]}")
    print()
    
    # Now run the migration
    from upgrade_user_session_device_detection import apply_migration
    
    try:
        from extensions import db
        from app import create_app
        
        print("🔄 Flask uygulaması başlatılıyor...")
        app = create_app()
        
        with app.app_context():
            success = apply_migration()
            sys.exit(0 if success else 1)
    
    except ModuleNotFoundError as e:
        print(f"❌ Modül hatası: {e}")
        print()
        print("💡 Çözüm: Lütfen backend root dizininden çalıştırın:")
        print(f"   cd {backend_dir}")
        print(f"   python migrations/upgrade_user_session_device_detection.py")
        sys.exit(1)
    
    except Exception as e:
        print(f"❌ Hata: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
