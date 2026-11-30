
"""Tests for application observability: metrics, HTTP logs and order logs."""

import logging
from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from app import config
from app.db import cursor
from app.main import app, _request_metrics
from app.order_status import change_status


def test_metrics_count_active_orders_and_orders_today(make_order):
    """Only received and preparing orders count as in progress."""

    today = datetime.now(config.LOCAL_TZ).replace(
        hour=12,
        minute=0,
        second=0,
        microsecond=0,
    )

    yesterday = today - timedelta(days=1)

    client = TestClient(app)

    before = client.get("/metrics")
    assert before.status_code == 200
    baseline = before.json()

    make_order(
        statut="recue",
        created_at=today,
    )

    make_order(
        statut="en_preparation",
        created_at=today,
    )

    make_order(
        statut="prete",
        created_at=today,
    )

    make_order(
        statut="servie",
        created_at=yesterday,
    )

    response = client.get("/metrics")

    assert response.status_code == 200

    metrics = response.json()

    assert (
        metrics["orders_in_progress"]
        == baseline["orders_in_progress"] + 2
    )

    assert (
        metrics["orders_today"]
        == baseline["orders_today"] + 3
    )


def test_metrics_request_count_and_average_response_time(monkeypatch):
    """HTTP metrics expose the current request count and average duration."""

    monkeypatch.setitem(
        _request_metrics,
        "count",
        5,
    )

    monkeypatch.setitem(
        _request_metrics,
        "total_duration_seconds",
        2.0,
    )

    response = TestClient(app).get("/metrics")

    assert response.status_code == 200

    metrics = response.json()

    assert metrics["request_count"] == 5
    assert metrics["average_response_time_ms"] == 400.0


def test_http_requests_are_logged(caplog):
    """Request logs include method, path, HTTP status and duration."""

    caplog.set_level(
        logging.INFO,
        logger="app.main",
    )

    response = TestClient(app).get("/docs")

    assert response.status_code == 200

    assert "HTTP request method=GET" in caplog.text
    assert "path=/docs" in caplog.text
    assert "status=200" in caplog.text
    assert "duration_ms=" in caplog.text


def test_tracking_token_is_not_exposed_in_request_logs(
    caplog,
    make_order,
):
    """Private customer tracking tokens must not appear in HTTP logs."""

    order = make_order()

    token = order["suivi_token"]

    caplog.set_level(
        logging.INFO,
        logger="app.main",
    )

    response = TestClient(app).get(
        f"/api/commandes/suivi/{token}"
    )

    assert response.status_code == 200

    assert token not in caplog.text
    assert "/api/commandes/suivi/{token}" in caplog.text


def test_order_status_change_is_logged(
    caplog,
    make_employe,
    make_order,
):
    """Successful order transitions are recorded in application logs."""

    employee = make_employe("cuisinier")

    actor = {
        "id": employee["id"],
        "role": "cuisinier",
    }

    order = make_order(statut="recue")

    caplog.set_level(
        logging.INFO,
        logger="app.order_status",
    )

    with cursor() as cur:
        result = change_status(
            cur,
            order["id"],
            "en_preparation",
            actor,
        )

    assert result["statut"] == "en_preparation"

    assert "Order status changed" in caplog.text
    assert f"order_id={order['id']}" in caplog.text
    assert "old_status=recue" in caplog.text
    assert "new_status=en_preparation" in caplog.text
    assert "actor_role=cuisinier" in caplog.text
