# -*- coding: utf-8 -*-
"""
Migration: Add device_limit column to user table

Revision ID: add_device_limit_to_user
Revises: 
Create Date: 2026-04-03

Bu migration User tablosuna device_limit kolonunu ekler.
Varsayılan değer: 5 cihaz
0 = Sınırsız cihaz desteği
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'add_device_limit_to_user'
down_revision = None  # Önceki migration ID'si varsa buraya yazın
branch_labels = None
depends_on = None


def upgrade():
    """
    User tablosuna device_limit kolonu ekle
    """
    # device_limit kolonunu ekle (varsayılan: 5)
    op.add_column('user', sa.Column('device_limit', sa.Integer(), 
                                    nullable=False, server_default='5'))
    
    # Index ekle (performans için)
    op.create_index('ix_user_device_limit', 'user', ['device_limit'], unique=False)
    
    print("✅ device_limit kolonu eklendi (varsayılan: 5)")


def downgrade():
    """
    Migration'ı geri al - device_limit kolonunu kaldır
    """
    # Index'i kaldır
    op.drop_index('ix_user_device_limit', table_name='user')
    
    # Kolonu kaldır
    op.drop_column('user', 'device_limit')
    
    print("⚠️ device_limit kolonu kaldırıldı")
