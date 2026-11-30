
"""Tests for /health: service availability and protection of connection details."""

from fastapi.testclient import TestClient

from app.main import app


class FakeConnection:
    def close(self):
        pass


class FakeRedis:
    def __init__(self, error=None):
        self.error = error

    def ping(self):
        if self.error:
            raise self.error
        return True

    def close(self):
        pass


def mock_database(monkeypatch, error=None):
    def connect(*args, **kwargs):
        if error:
            raise error
        return FakeConnection()

    monkeypatch.setattr("app.main.psycopg2.connect", connect)


def mock_redis(monkeypatch, error=None):
    client = FakeRedis(error)

    monkeypatch.setattr(
        "app.main.redis.Redis.from_url",
        lambda *args, **kwargs: client,
    )


def test_health_ok(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://test_user:test_password@localhost:5432/test_db",
    )

    mock_database(monkeypatch)
    mock_redis(monkeypatch)

    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "OK",
        "database": "connected",
        "redis": "connected",
    }


def test_health_database_error_hides_details(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://secret_user:secret_pw@host-inconnu.invalid:5432/secret_db",
    )

    mock_database(
        monkeypatch,
        RuntimeError(
            "secret_user secret_pw host-inconnu secret_db"
        ),
    )
    mock_redis(monkeypatch)

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "ERROR",
        "database": "unavailable",
        "redis": "connected",
    }

    for secret in (
        "secret_user",
        "secret_pw",
        "host-inconnu",
        "secret_db",
    ):
        assert secret not in response.text


def test_health_redis_error_hides_details(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://test_user:test_password@localhost:5432/test_db",
    )

    mock_database(monkeypatch)
    mock_redis(
        monkeypatch,
        RuntimeError("redis-secret-host redis-secret-password"),
    )

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "ERROR",
        "database": "connected",
        "redis": "unavailable",
    }

    assert "redis-secret-host" not in response.text
    assert "redis-secret-password" not in response.text


def test_health_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    mock_redis(monkeypatch)

    response = TestClient(app).get("/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "ERROR",
        "database": "unavailable",
        "redis": "connected",
    }

    assert "DATABASE_URL" not in response.text
