#!/usr/bin/env python
from app import create_app
from extensions import db
from sqlalchemy import text

app = create_app()
with app.app_context():
    try:
        db.session.execute(text("ALTER TABLE museum_items ADD COLUMN date VARCHAR(250);"))
        db.session.commit()
        print("Successfully added date column to museum_items.")
    except Exception as e:
        print(f"Error: {e}")
        db.session.rollback()
