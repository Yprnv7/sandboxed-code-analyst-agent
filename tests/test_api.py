"""Integration tests for FastAPI agent endpoints."""

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_health() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


def test_execute_and_chat_endpoints() -> None:
    # 1. Execute
    exec_resp = client.post(
        "/v1/agent/execute",
        json={"session_id": "api-s1", "code": "x = 42\ny = 8"},
    )
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "SUCCESS"

    # 2. Inspect session state
    state_resp = client.get("/v1/agent/sessions/api-s1/state")
    assert state_resp.status_code == 200
    names = [v["name"] for v in state_resp.json()["variables"]]
    assert "x" in names
    assert "y" in names

    # 3. Chat turn
    chat_resp = client.post(
        "/v1/agent/chat",
        json={
            "session_id": "api-s1",
            "prompt": "Calculate product of x and y",
            "code": "product = x * y\nprint(f'Product: {product}')",
        },
    )
    assert chat_resp.status_code == 200
    data = chat_resp.json()
    assert "Product: 336" in data["execution_result"]["stdout"]

    # 4. Delete session
    del_resp = client.delete("/v1/agent/sessions/api-s1")
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"

    # 5. Verify deleted session 404
    get_after = client.get("/v1/agent/sessions/api-s1/state")
    assert get_after.status_code == 404


def test_validation_errors() -> None:
    resp1 = client.post("/v1/agent/execute", json={"code": ""})
    assert resp1.status_code == 400

    resp2 = client.post("/v1/agent/chat", json={"prompt": "", "code": "x = 1"})
    assert resp2.status_code == 400

    resp3 = client.delete("/v1/agent/sessions/non-existent")
    assert resp3.status_code == 404
