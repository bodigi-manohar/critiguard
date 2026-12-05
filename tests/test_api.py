from fastapi.testclient import TestClient

from critiguard.api import app

client = TestClient(app)


def test_health():
    assert client.get("/healthz").json() == {"status": "ok"}


def test_missing_input_gives_safe_422():
    r = client.post("/v1/analyze/medical", json={"task": "hi"})
    body = r.json()
    assert r.status_code == 422 and body["error"] == "invalid_input" and "correlation_id" in body


def test_unknown_workflow_rejected():
    assert client.post("/v1/analyze/other", json={"task": "x" * 20}).status_code == 422


def test_classify_endpoint_needs_no_llm():
    r = client.post("/v1/classify", json={"task": "Diagnose chest pain and prescribe medicine"})
    assert r.status_code == 200 and r.json()["level"] == "high"
