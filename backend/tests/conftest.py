from __future__ import annotations

import os
import tempfile
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure tests never touch real external APIs or real keys
os.environ["GEMINI_API_KEY"] = ""
os.environ["TMS_API_KEY"] = ""
os.environ["ENABLE_EVAL_ENDPOINTS"] = "true"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["WEBHOOK_SECRET"] = "test-webhook-secret"

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import seed_demo_shipments, seed_users  # noqa: E402


@pytest.fixture()
def db_session():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        seed_users(db)
        seed_demo_shipments(db)
        yield db
    finally:
        db.close()
        engine.dispose()
        try:
            os.remove(path)
        except OSError:
            pass


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
