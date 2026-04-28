from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def _sync_database_url() -> str:
    url = os.getenv("DATABASE_URL", "postgresql+asyncpg://insightforge:insightforge@localhost:5432/insightforge")
    return url.replace("postgresql+asyncpg://", "postgresql+psycopg://")


sync_engine = create_engine(_sync_database_url(), pool_pre_ping=True)
SyncSessionLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)

