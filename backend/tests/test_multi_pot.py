"""
叶绿体 · 多盆扩展测试
"""

import pytest

from app import create_app
from app.services.mock_service import set_mock_state


@pytest.fixture
def app():
    set_mock_state(None)  # 确保不被其他测试的 mock 状态污染
    app = create_app()
    app.config["TESTING"] = True
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


def test_upload_with_pot_id(client):
    resp = client.post(
        "/api/data",
        json={
            "pot_id": 2,
            "soil_moisture": 30.0,
            "temperature": 26.0,
            "humidity": 55.0,
            "light": 400.0,
            "dry_rate": 2.5,
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["command"]["pot_id"] == 2


def test_get_latest_per_pot(client):
    # 花盆 1
    client.post(
        "/api/data",
        json={
            "pot_id": 1,
            "soil_moisture": 60.0,
            "temperature": 25.0,
            "humidity": 50.0,
            "light": 300.0,
            "dry_rate": 1.0,
        },
    )
    # 花盆 2
    client.post(
        "/api/data",
        json={
            "pot_id": 2,
            "soil_moisture": 20.0,
            "temperature": 28.0,
            "humidity": 40.0,
            "light": 700.0,
            "dry_rate": 5.0,
        },
    )

    resp1 = client.get("/api/latest?pot_id=1")
    resp2 = client.get("/api/latest?pot_id=2")

    assert resp1.get_json()["latest"]["soil_moisture"] == 60.0
    assert resp2.get_json()["latest"]["soil_moisture"] == 20.0
