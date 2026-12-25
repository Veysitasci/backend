# -*- coding: utf-8 -*-
"""
SQLite (data/fikir_app.db) -> Neon Free PostgreSQL Migration Script

Usage (PowerShell):
    $env:NEON_DATABASE_URL="postgresql://user:pass@ep-xxx.region.aws.neon.tech/neondb?sslmode=require"
    python scripts/migrate_sqlite_to_neon.py

Notes:
- Use Neon's DIRECT (non-pooler) URL for schema creation & bulk migration, then use the
  POOLED (`-pooler`) URL in Vercel `DATABASE_URL` for serverless runtime.
- Resets PostgreSQL SERIAL sequences after copying rows so subsequent INSERTs work cleanly.
"""
import os
import sys
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine, MetaData, text

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR.parent) not in sys.path:
    sys.path.insert(0, str(BASE_DIR.parent))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def normalize_pg_url(url: str) -> str:
    url = url.strip()
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://") and "+psycopg" not in url:
        try:
            import psycopg  # noqa: F401
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        except ImportError:
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    if "sslmode=" not in url:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}sslmode=require"
    return url


def main():
    sqlite_path = Path(os.getenv("SQLITE_PATH", str(BASE_DIR / "data" / "fikir_app.db")))
    pg_url = os.getenv("NEON_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not pg_url or "sqlite" in pg_url:
        print("ERROR: Set NEON_DATABASE_URL (PostgreSQL connection string) before running.")
        sys.exit(1)
    if not sqlite_path.exists():
        print(f"ERROR: SQLite file not found: {sqlite_path}")
        sys.exit(1)

    pg_url = normalize_pg_url(pg_url)
    print(f"Source SQLite : {sqlite_path} ({sqlite_path.stat().st_size / 1024:.1f} KB)")
    print(f"Target Neon PG: {pg_url.split('@')[-1]}")

    # 1. Create schema on Neon via Flask models
    os.environ["DATABASE_URL"] = pg_url
    os.environ["USE_SQLITE"] = "false"
    os.environ["RUN_STARTUP_MIGRATIONS"] = "true"
    from backend.app import create_app
    from backend.extensions import db

    app = create_app()
    with app.app_context():
        db.create_all()
        print("Schema verified on Neon PostgreSQL.")

    # 2. Copy all tables from SQLite -> PostgreSQL in dependency order
    src_conn = sqlite3.connect(str(sqlite_path))
    src_conn.row_factory = sqlite3.Row
    src_cur = src_conn.cursor()
    sqlite_tables = {
        r[0]
        for r in src_cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }

    pg_engine = create_engine(pg_url)
    meta = MetaData()
    meta.reflect(bind=pg_engine)

    with pg_engine.begin() as pg_conn:
        # Disable FK checks during bulk load (session_replication_role requires superuser on some hosts,
        # so we copy in MetaData.sorted_tables dependency order instead).
        total_copied = 0
        for table in meta.sorted_tables:
            tname = table.name
            if tname not in sqlite_tables:
                continue

            rows = src_cur.execute(f'SELECT * FROM "{tname}"').fetchall()
            if not rows:
                continue

            pg_cols = {c.name for c in table.columns}
            bool_cols = {c.name for c in table.columns if str(c.type).upper() == "BOOLEAN"}

            payload = []
            for r in rows:
                item = {}
                for k in r.keys():
                    if k not in pg_cols:
                        continue
                    val = r[k]
                    if k in bool_cols and val is not None:
                        val = bool(val)
                    item[k] = val
                payload.append(item)

            existing = pg_conn.execute(text(f'SELECT COUNT(*) FROM "{tname}"')).scalar() or 0
            if existing > 0:
                print(f"  [SKIP] {tname}: already has {existing} rows in Neon")
                continue

            pg_conn.execute(table.insert(), payload)
            total_copied += len(payload)
            print(f"  [OK]   {tname}: copied {len(payload)} rows")

            # Sync primary key sequence if integer `id` exists
            if "id" in pg_cols:
                try:
                    pg_conn.execute(
                        text(
                            f"""
                            SELECT setval(
                                pg_get_serial_sequence('"{tname}"', 'id'),
                                COALESCE((SELECT MAX(id) FROM "{tname}"), 1),
                                true
                            )
                            """
                        )
                    )
                except Exception:
                    pass

    src_conn.close()
    print(f"\nMigration complete! Total rows copied: {total_copied}")


if __name__ == "__main__":
    main()
