from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["notes"] >= 1


def test_search_hides_drafts_by_default():
    response = client.get("/search", params={"q": "faq clinical research"})
    assert response.status_code == 200
    data = response.json()
    titles = [item["title"] for item in data]
    assert "FAQ Clinical Research" not in titles


def test_ask_returns_citations():
    response = client.post("/ask", json={"question": "เอกสารที่ต้องใช้มีอะไรบ้าง"})
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert len(data["supporting_notes"]) >= 1
    assert len(data["citations"]) >= 1
    assert "line_start" in data["citations"][0]


def test_admin_can_approve_note():
    response = client.post("/admin/approve/FAQ Clinical Research", json={"approval_status": "approved"})
    assert response.status_code == 200
    assert response.json()["approval_status"] == "approved"

    response = client.get("/search", params={"q": "faq clinical research"})
    assert response.status_code == 200
    titles = [item["title"] for item in response.json()]
    assert "FAQ Clinical Research" in titles
