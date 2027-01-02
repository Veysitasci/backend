# -*- coding: utf-8 -*-
"""
Hesap silme: kullanıcıya bağlı tüm satırları tek işlemde (transaction) temizler.

Elle tutulan tablo listesi yeni tablolar eklendikçe eksik kalıyor ve yabancı anahtar
hatasıyla silmeyi tümden engelliyordu. Bu yüzden bağlar veritabanı şemasından okunur.

- Kişiye ait satırlar (user_id / reporter_id) alt kayıtlarıyla birlikte silinir.
- Topluluğa ait içerik (etkinlik, duyuru, hatim...) kalır, kişiyle bağı koparılır.
"""
from sqlalchemy import MetaData, delete, select, update

OWNER_COLUMNS = {'user_id', 'reporter_id'}


class AccountDeletionBlocked(Exception):
    """Hesap, devredilecek başka yönetici olmadığı için silinemez."""


def _references(metadata, table):
    """`table`a yabancı anahtarla bağlı sütunlar."""
    return [(column, fk.column)
            for other in metadata.sorted_tables
            for column in other.columns
            for fk in column.foreign_keys
            if fk.column.table is table]


def _delete_rows(session, metadata, table, condition):
    """Koşula uyan satırları, onlara bağlı alt kayıtlarla birlikte siler."""
    for column, target in _references(metadata, table):
        linked = column.in_(select(target).where(condition).scalar_subquery())
        if column.nullable:
            session.execute(update(column.table).where(linked).values({column.name: None}))
        elif column.table is not table:
            _delete_rows(session, metadata, column.table, linked)
    session.execute(delete(table).where(condition))


def delete_user_completely(session, user_id):
    """Kullanıcıyı ve kişisel verilerini siler. Commit/rollback çağırana aittir."""
    metadata = MetaData()
    metadata.reflect(bind=session.connection())
    users = metadata.tables['user']

    for column, _ in _references(metadata, users):
        mine = column == user_id
        if column.name in OWNER_COLUMNS:
            _delete_rows(session, metadata, column.table, mine)
        elif column.nullable:
            session.execute(update(column.table).where(mine).values({column.name: None}))
        elif session.execute(select(column).where(mine).limit(1)).first():
            # Yöneticinin yazdığı duyuru/kayıt: topluluk içeriği kaybolmasın diye devredilir
            heir = session.execute(
                select(users.c.id)
                .where(users.c.role.in_(['admin', 'super_admin']), users.c.id != user_id)
                .order_by(users.c.id).limit(1)
            ).scalar()
            if heir is None:
                raise AccountDeletionBlocked()
            session.execute(update(column.table).where(mine).values({column.name: heir}))

    # Yabancı anahtarı olmayan bağ: üstlenilen cüzler yeniden boşa çıkar
    parts = metadata.tables.get('hatim_part')
    if parts is not None:
        session.execute(
            update(parts).where(parts.c.atanan_kullanici_id == str(user_id)).values(
                atanan_kullanici=None, atanan_kullanici_id=None, durum='Boş',
                alinma_tarihi=None, okunma_tarihi=None))

    session.execute(delete(users).where(users.c.id == user_id))
