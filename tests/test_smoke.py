"""烟雾测试：不依赖 seekdb / PowerContext，验证应用能启动、页面能开。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_200():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["db"] in ("up", "down")


def test_index_page():
    r = client.get("/")
    assert r.status_code == 200
    assert "StudySeek" in r.text
