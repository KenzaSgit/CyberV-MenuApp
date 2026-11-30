"""Le point /health ne doit jamais renvoyer le détail d'une erreur (hôte, utilisateur, mot de passe...)."""
from fastapi.testclient import TestClient

from app.main import app


def test_health_ok():
    r = TestClient(app).get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "OK", "database": "connected"}


def test_health_error_hides_details(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://secret_user:secret_pw@host-inconnu.invalid:5432/secret_db")
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert r.json() == {"status": "ERROR", "database": "unavailable"}
    for mot in ("secret_user", "secret_pw", "host-inconnu", "secret_db"):
        assert mot not in r.text


def test_health_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert "DATABASE_URL" not in r.text
