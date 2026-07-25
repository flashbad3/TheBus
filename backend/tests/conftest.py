from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Force settings before app import
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
os.environ.setdefault("RAZORPAY_KEY_SECRET", "replace_me")
os.environ.setdefault("RAZORPAY_WEBHOOK_SECRET", "replace_me")
os.environ.setdefault("ADMIN_API_KEY", "test-admin")
os.environ.setdefault("JWT_SECRET", "test-jwt")
os.environ.setdefault("TICKET_HMAC_SECRET", "test-ticket")

from app.core.db import Base, get_db
from app.core.settings import get_settings
from app.main import app
from app.services.config_import import ConfigImportService

get_settings.cache_clear()

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config" / "bengaluru"


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded(db_session: Session) -> Session:
    ConfigImportService(db_session).import_dir(CONFIG_DIR, source="test")
    return db_session
