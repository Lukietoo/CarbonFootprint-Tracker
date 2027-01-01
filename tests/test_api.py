"""End-to-end tests for the FastAPI backend, run against a throwaway SQLite DB.

No API keys are used: the Climatiq and OpenAI clients fall back to local
estimates and rule-based suggestions when their keys are empty.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend import main
from backend.database import Base, get_db


@pytest.fixture()
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    # Keep the test hermetic: never reach Climatiq or OpenAI.
    monkeypatch.setattr(main.carbon_estimator, "api_key", "")
    monkeypatch.setattr(main.suggestion_generator, "client", None, raising=False)
    # Don't let startup create the real ./carbon_tracker.db.
    monkeypatch.setattr(main, "init_db", lambda: None)
    main.app.dependency_overrides[get_db] = override_get_db
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()


def test_health(client):
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_upload_csv_with_dates(client):
    csv = (
        "date,description,amount\n"
        "2024-01-15,Whole Foods Market,87.50\n"
        "2024-01-16,Shell Gas Station,45.00\n"
    ).encode()
    r = client.post("/api/transactions/upload", files={"file": ("t.csv", csv, "text/csv")})
    assert r.status_code == 200, r.text
    body = r.json()
    assert [t["description"] for t in body] == ["Whole Foods Market", "Shell Gas Station"]
    assert body[0]["date"].startswith("2024-01-15")
    assert all(t["carbon_kg"] > 0 for t in body)

    listed = client.get("/api/transactions").json()
    assert len(listed) == 2


def test_upload_csv_without_date_column_and_extra_columns(client):
    csv = b"merchant,total,category,qty\nUnited Airlines,350,travel,2\nStarbucks,6.75,,1\n"
    r = client.post("/api/transactions/upload", files={"file": ("t.csv", csv, "text/csv")})
    assert r.status_code == 200, r.text
    assert len(r.json()) == 2


def test_upload_csv_with_unparseable_date(client):
    csv = b"date,description,amount\nnot-a-date,Target,20\n"
    r = client.post("/api/transactions/upload", files={"file": ("t.csv", csv, "text/csv")})
    assert r.status_code == 200, r.text
    assert len(r.json()) == 1


def test_upload_repo_sample_csv(client):
    with open("sample_data.csv", "rb") as f:
        r = client.post("/api/transactions/upload", files={"file": ("s.csv", f, "text/csv")})
    assert r.status_code == 200, r.text
    assert len(r.json()) > 0


def test_manual_transaction_dashboard_and_suggestions(client):
    r = client.post(
        "/api/transactions",
        json={"description": "Shell Gas", "amount": 40, "date": "2024-02-01"},
    )
    assert r.status_code == 200, r.text
    assert r.json()["category"] == "transportation_car"

    dash = client.get("/api/dashboard").json()
    assert dash["transaction_count"] == 1
    assert dash["top_category"] == "transportation_car"

    sugg = client.get("/api/suggestions").json()
    assert len(sugg) >= 1


def test_sample_data_endpoint(client):
    r = client.post("/api/sample-data")
    assert r.status_code == 200
    assert client.get("/api/dashboard").json()["transaction_count"] == 10
