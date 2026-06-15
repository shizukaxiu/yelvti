"""
叶绿体 · 新硬件扩展 API 测试

覆盖多盆 pots 数组、摄像头、设备/花盆管理等。
"""

import base64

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


def test_upload_pots_array(client):
    resp = client.post(
        "/api/data",
        json={
            "device_id": "esp32_p4_001",
            "temperature": 25.0,
            "humidity": 55.0,
            "light": 400.0,
            "pots": [
                {"pot_id": 1, "soil_moisture": 60.0, "dry_rate": 1.0},
                {"pot_id": 2, "soil_moisture": 30.0, "dry_rate": 3.0},
            ],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert "command" in data


def test_all_latest(client):
    client.post(
        "/api/data",
        json={
            "pots": [
                {"pot_id": 1, "soil_moisture": 60.0, "temperature": 25, "humidity": 50, "light": 300, "dry_rate": 1},
                {"pot_id": 2, "soil_moisture": 30.0, "temperature": 25, "humidity": 50, "light": 300, "dry_rate": 3},
            ]
        },
    )
    resp = client.get("/api/all-latest")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["data"]) >= 2


def test_capture_image(client):
    image_bytes = b"fake-image-data"
    b64 = base64.b64encode(image_bytes).decode("ascii")
    resp = client.post(
        "/api/capture",
        json={
            "device_id": "esp32_p4_001",
            "pot_id": 1,
            "image": b64,
            "mime_type": "image/jpeg",
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert "image_id" in data

    # 列表
    resp = client.get("/api/images")
    assert resp.status_code == 200
    images = resp.get_json()["images"]
    assert len(images) >= 1

    # 查看
    image_id = images[0]["id"]
    resp = client.get(f"/api/images/{image_id}")
    assert resp.status_code == 200
    assert resp.data == image_bytes


def test_pots_crud(client):
    # 创建
    resp = client.post(
        "/api/pots",
        json={"pot_id": 9, "name": "测试盆", "plant_type": "绿萝"},
    )
    assert resp.status_code == 200

    # 列表
    resp = client.get("/api/pots")
    pots = resp.get_json()["pots"]
    assert any(p["pot_id"] == 9 for p in pots)

    # 详情
    resp = client.get("/api/pots/9")
    assert resp.status_code == 200
    assert resp.get_json()["pot"]["name"] == "测试盆"

    # 更新
    resp = client.put("/api/pots/9", json={"name": "更新后的盆"})
    assert resp.status_code == 200

    # 删除
    resp = client.delete("/api/pots/9")
    assert resp.status_code == 200


def test_devices_list(client):
    client.post(
        "/api/data",
        json={
            "device_id": "esp32_p4_test",
            "soil_moisture": 50,
            "temperature": 25,
            "humidity": 50,
            "light": 300,
            "dry_rate": 1,
        },
    )
    resp = client.get("/api/devices")
    assert resp.status_code == 200
    devices = resp.get_json()["devices"]
    assert any(d["device_id"] == "esp32_p4_test" for d in devices)
