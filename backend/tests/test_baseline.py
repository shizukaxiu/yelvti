"""
叶绿体 · 基线测试

验证应用能正常启动，核心端点可访问。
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


def test_ping(client):
    resp = client.get("/api/ping")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["code"] == 200
    assert data["msg"] == "pong"
    assert "time" in data


def test_index_page(client):
    resp = client.get("/")
    assert resp.status_code == 200
