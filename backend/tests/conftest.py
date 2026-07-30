from __future__ import annotations

import csv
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
# Tests never call live Google — planner is patched to a recorded steps fixture.
os.environ.setdefault("GOOGLE_ROUTES_API_KEY", "test-fixture-not-a-real-key")

from app.core.db import Base, get_db
from app.core.settings import get_settings
from app.main import app
from app.services.config_import import ConfigImportService
from app.services.user_seed import seed_users_from_csv

get_settings.cache_clear()

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "config" / "bengaluru"
USERS_CSV = ROOT / "config" / "demo_users.csv"


def load_seed_login() -> tuple[str, str]:
    """Read username/password from the same CSV used to seed the DB (not hardcoded)."""
    with USERS_CSV.open(encoding="utf-8", newline="") as fh:
        row = next(csv.DictReader(fh))
    return row["username"].strip(), row["password"]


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
    """HTTP client with DB override + Google Routes stubbed from fixture JSON."""
    import json
    from unittest.mock import patch

    from app.services.planner import GoogleRoutesClient

    fixture_path = Path(__file__).resolve().parent / "fixtures" / "google_transit_steps.json"
    steps = json.loads(fixture_path.read_text(encoding="utf-8"))

    def _fake_compute(
        self: GoogleRoutesClient,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float,
        departure_time: str | None = None,
    ) -> list:
        return steps

    def _override() -> Generator[Session, None, None]:
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override
    with patch.object(GoogleRoutesClient, "compute_transit_route", _fake_compute):
        with TestClient(app) as c:
            yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def seeded(db_session: Session) -> Session:
    ConfigImportService(db_session).import_dir(CONFIG_DIR, source="test")
    seed_users_from_csv(db_session, USERS_CSV)
    return db_session


@pytest.fixture()
def auth_headers(client: TestClient, seeded: Session) -> dict[str, str]:
    username, password = load_seed_login()
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}
