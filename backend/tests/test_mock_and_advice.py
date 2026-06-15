"""
叶绿体 · 模拟数据与建议服务测试
"""

import pytest

from app import create_app
from app.services.mock_service import generate_mock_latest, get_mock_history, get_mock_state, set_mock_state


@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


def test_mock_dry(client):
    resp = client.post("/api/mock-dry")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["mock_mode"] == "dry"
    assert data["latest"]["soil_moisture"] < 40
    assert len(data["history"]) == 24


def test_mock_wet(client):
    resp = client.post("/api/mock-wet")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["mock_mode"] == "wet"
    assert data["latest"]["soil_moisture"] > 60


def test_mock_reset(client):
    client.post("/api/mock-dry")
    resp = client.post("/api/mock-reset")
    assert resp.status_code == 200
    assert resp.get_json()["mock_mode"] is None
    assert get_mock_state() is None


def test_advice_with_mock(client):
    client.post("/api/mock-dry")
    resp = client.get("/api/advice")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "advice" in data
    assert data["mock_mode"] == "dry"


def test_advice_refresh(client):
    client.post("/api/config", json={"plant_type": "绿萝"})
    client.post(
        "/api/data",
        json={
            "soil_moisture": 20.0,
            "temperature": 30.0,
            "humidity": 40.0,
            "light": 800.0,
            "dry_rate": 5.0,
        },
    )
    resp = client.post("/api/advice/refresh")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["cached"] is False
