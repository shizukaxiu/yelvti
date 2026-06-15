"""
叶绿体 · API Token 鉴权测试
"""

import pytest

from app import create_app


@pytest.fixture
def app_with_token(monkeypatch):
    monkeypatch.setenv("API_TOKEN", "test-token-123")
    app = create_app()
    app.config["TESTING"] = True
    yield app


@pytest.fixture
def client_with_token(app_with_token):
    return app_with_token.test_client()


@pytest.fixture
def app_no_token(monkeypatch):
    monkeypatch.delenv("API_TOKEN", raising=False)
    app = create_app()
    app.config["TESTING"] = True
    yield app


@pytest.fixture
def client_no_token(app_no_token):
    return app_no_token.test_client()


def test_no_token_unauthorized(client_with_token):
    resp = client_with_token.post("/api/data", json={"soil_moisture": 50})
    assert resp.status_code == 401


def test_wrong_token_forbidden(client_with_token):
    resp = client_with_token.post(
        "/api/data",
        json={"soil_moisture": 50},
        headers={"X-API-Token": "wrong"},
    )
    assert resp.status_code == 403


def test_valid_token_allowed(client_with_token):
    resp = client_with_token.post(
        "/api/data",
        json={"soil_moisture": 50, "temperature": 25, "humidity": 50, "light": 300, "dry_rate": 1},
        headers={"X-API-Token": "test-token-123"},
    )
    assert resp.status_code == 200


def test_token_disabled_by_default(client_no_token):
    # 未配置 API_TOKEN 时，/api/data 不应要求鉴权
    resp = client_no_token.post(
        "/api/data",
        json={"soil_moisture": 50, "temperature": 25, "humidity": 50, "light": 300, "dry_rate": 1},
    )
    assert resp.status_code == 200
