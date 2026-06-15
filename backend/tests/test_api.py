"""
叶绿体 · 核心 API 测试

覆盖传感器上传、最新数据、设备状态、植物、天气、配置等端点。
"""

import pytest

from app import create_app


@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
    yield app


@pytest.fixture
def client(app):
    return app.test_client()


def test_receive_sensor_data(client):
    payload = {
        "device_id": "esp32_test",
        "pot_id": 1,
        "soil_moisture": 45.5,
        "temperature": 24.0,
        "humidity": 58.0,
        "light": 320.0,
        "dry_rate": 3.2,
        "water_level": True,
        "battery": 78,
        "led_status": "green",
    }
    resp = client.post("/api/data", json=payload)
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "command" in data


def test_get_latest_after_upload(client):
    # 上传一条数据
    client.post(
        "/api/data",
        json={
            "soil_moisture": 50.0,
            "temperature": 25.0,
            "humidity": 60.0,
            "light": 300.0,
            "dry_rate": 2.0,
        },
    )
    resp = client.get("/api/latest")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["latest"] is not None
    assert "history" in data


def test_status(client):
    resp = client.get("/api/status")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "online" in data
    assert "watering_mode" in data


def test_plants_list(client):
    resp = client.get("/api/plants")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert len(data["plants"]) > 0
    assert "绿萝" in [p["name"] for p in data["plants"]]


def test_plant_search(client):
    resp = client.get("/api/plants?q=绿萝")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["plants"]) > 0
    assert data["plants"][0]["name"] == "绿萝"


def test_plant_detail(client):
    resp = client.get("/api/plants/绿萝")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["plant"]["name"] == "绿萝"


def test_forecast(client):
    resp = client.get("/api/forecast")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "forecast" in data
    assert "rain_summary" in data


def test_config(client):
    resp = client.post(
        "/api/config",
        json={"plant_type": "薄荷", "location": "nanjing", "lat": 32.06, "lon": 118.78},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["plant"]["name"] == "薄荷"


def test_run_mode(client):
    resp = client.post("/api/run-mode", json={"run_mode": "interval"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["run_mode"] == "interval"

    resp = client.get("/api/run-mode")
    assert resp.get_json()["run_mode"] == "interval"


def test_watering_mode(client):
    resp = client.post("/api/mode", json={"mode": "manual"})
    assert resp.status_code == 200

    resp = client.get("/api/mode")
    assert resp.get_json()["mode"] == "manual"


def test_manual_pump_requires_manual_mode(client):
    # 确保为 manual 模式
    client.post("/api/mode", json={"mode": "manual"})
    resp = client.post("/api/pump", json={"duration": 3})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["command"]["water"] is True


def test_manual_pump_rejected_in_auto_mode(client):
    client.post("/api/mode", json={"mode": "auto"})
    resp = client.post("/api/pump", json={"duration": 3})
    assert resp.status_code == 403


def test_advice(client):
    resp = client.get("/api/advice")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "advice" in data


def test_llm_config(client):
    resp = client.get("/api/llm-config")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "presets" in data
