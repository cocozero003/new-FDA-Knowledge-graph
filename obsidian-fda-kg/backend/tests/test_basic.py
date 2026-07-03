import atexit
import os
import shutil
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient


_TEMP_DIR = tempfile.TemporaryDirectory()
atexit.register(_TEMP_DIR.cleanup)

REPO_ROOT = Path(__file__).resolve().parents[2]
TEST_VAULT = Path(_TEMP_DIR.name) / "sample_vault"
TEST_DB = Path(_TEMP_DIR.name) / "test.db"
shutil.copytree(REPO_ROOT / "sample_vault", TEST_VAULT)

faq_note = TEST_VAULT / "FAQ Clinical Research.md"
faq_note.write_text(
    faq_note.read_text(encoding="utf-8").replace("approval_status: approved", "approval_status: draft", 1),
    encoding="utf-8",
)
(TEST_VAULT / "Restricted Internal.md").write_text(
    """---
type: policy
owner_unit: Security
approval_status: approved
access_level: restricted
---

# Restricted Internal

Restricted operational detail.
""",
    encoding="utf-8",
)

os.environ["OBSIDIAN_VAULT_PATH"] = str(TEST_VAULT)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["JWT_SECRET_KEY"] = "test-secret"
os.environ["ENABLE_LLM_ANSWERS"] = "true"
os.environ["LLM_PROVIDER"] = "mock"

from app.auth import create_user
from app.db import SessionLocal, engine
from app.main import app, service


client = TestClient(app)
atexit.register(engine.dispose)


def seed_users() -> None:
    db = SessionLocal()
    try:
        create_user(db, "user@example.com", "password123", role="user")
        create_user(db, "reviewer@example.com", "password123", role="reviewer")
        create_user(db, "admin@example.com", "password123", role="admin")
    finally:
        db.close()


seed_users()


def auth_headers(email: str) -> dict[str, str]:
    response = client.post("/auth/login", json={"email": email, "password": "password123"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


USER_AUTH = auth_headers("user@example.com")
REVIEWER_AUTH = auth_headers("reviewer@example.com")
ADMIN_AUTH = auth_headers("admin@example.com")


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["notes"] >= 1


def test_cors_allows_localhost_frontend():
    response = client.options(
        "/health",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"


def test_openapi_tags_are_grouped():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    tags = {tag["name"] for tag in response.json()["tags"]}
    assert {"Health", "Auth", "Ask", "Search", "Notes", "Graph", "Admin"}.issubset(tags)


def test_register_login_and_me():
    response = client.post("/auth/register", json={"email": "new-user@example.com", "password": "password123"})
    assert response.status_code == 200
    assert response.json()["role"] == "user"

    response = client.post("/auth/login", json={"email": "new-user@example.com", "password": "password123"})
    assert response.status_code == 200
    token = response.json()["access_token"]

    response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["email"] == "new-user@example.com"


def test_login_rejects_bad_credentials():
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "wrong-password"})
    assert response.status_code == 401


def test_search_hides_drafts_by_default():
    response = client.get("/search", params={"q": "faq clinical research"}, headers=USER_AUTH)
    assert response.status_code == 200
    titles = [item["title"] for item in response.json()]
    assert "FAQ Clinical Research" not in titles


def test_search_returns_chunk_line_metadata_and_tfidf_fallback():
    response = client.get("/search", params={"q": "required documents"}, headers=USER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    first = data[0]
    assert first["chunk_id"]
    assert first["line_start"] >= 1
    assert first["line_end"] >= first["line_start"]
    assert first["retrieval_mode"] in {"tfidf", "hybrid"}


def test_ask_returns_citations():
    response = client.post("/ask", json={"question": "required documents"}, headers=USER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert len(data["supporting_notes"]) >= 1
    assert len(data["citations"]) >= 1
    assert "line_start" in data["citations"][0]
    assert data["citations"][0]["line_end"] >= data["citations"][0]["line_start"]


def test_generated_answer_uses_mock_provider_and_cites_sources():
    response = client.post(
        "/ask",
        json={"question": "required documents", "answer_mode": "generated"},
        headers=USER_AUTH,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["answer_mode"] == "generated"
    assert "Mock grounded answer" in data["answer"]
    assert "[1]" in data["answer"]
    assert len(data["citations"]) >= 1


def test_generated_answer_refuses_without_supporting_sources():
    response = client.post(
        "/ask",
        json={"question": "zzzzqxyvnotfound", "answer_mode": "generated"},
        headers=USER_AUTH,
    )
    assert response.status_code == 200
    data = response.json()
    assert "does not contain enough information" in data["answer"]
    assert data["citations"] == []


def test_notes_endpoint_lists_visible_notes_for_user():
    response = client.get("/notes", headers=USER_AUTH)
    assert response.status_code == 200
    data = response.json()
    titles = [note["title"] for note in data]
    assert len(data) >= 1
    assert {"id", "title", "path", "approval_status", "access_level", "metadata"}.issubset(data[0])
    assert "FAQ Clinical Research" not in titles
    assert "Restricted Internal" not in titles


def test_reviewer_can_view_draft_and_restricted_notes():
    response = client.get("/notes", headers=REVIEWER_AUTH)
    assert response.status_code == 200
    titles = [note["title"] for note in response.json()]
    assert "FAQ Clinical Research" in titles
    assert "Restricted Internal" in titles


def test_note_detail_endpoint_returns_note_for_reviewer():
    response = client.get("/notes/FAQ Clinical Research", headers=REVIEWER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "FAQ Clinical Research"
    assert data["title"] == "FAQ Clinical Research"
    assert "content" in data
    assert "links" in data
    assert "outgoing_links" in data
    assert "incoming_links" in data


def test_note_detail_shows_incoming_backlinks():
    response = client.get("/notes/Required Documents", headers=REVIEWER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert "FAQ Clinical Research" in data["incoming_links"]


def test_note_detail_endpoint_returns_404_for_missing_note():
    response = client.get("/notes/Missing Note", headers=USER_AUTH)
    assert response.status_code == 404
    assert "Note not found" in response.json()["detail"]


def test_user_cannot_view_restricted_note():
    response = client.get("/notes/Restricted Internal", headers=USER_AUTH)
    assert response.status_code == 404


def test_reviewer_can_upload_markdown_note_and_admin_can_edit_metadata():
    markdown = """---
title: Uploaded Office Note
type: draft
owner_unit: Intake
approval_status: approved
access_level: internal
---

# Uploaded Office Note

This office note links to [[Required Documents]].
"""
    response = client.post(
        "/notes/upload",
        files={"file": ("Uploaded Office Note.md", markdown, "text/markdown")},
        headers=REVIEWER_AUTH,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Uploaded Office Note"
    assert data["approval_status"] == "draft"

    response = client.patch(
        "/notes/Uploaded Office Note/metadata",
        json={
            "approval_status": "approved",
            "access_level": "public",
            "owner_unit": "OSSC",
            "type": "policy",
        },
        headers=ADMIN_AUTH,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["approval_status"] == "approved"
    assert data["access_level"] == "public"
    assert data["metadata"]["owner_unit"] == "OSSC"
    assert data["metadata"]["type"] == "policy"

    response = client.get("/notes/Uploaded Office Note", headers=USER_AUTH)
    assert response.status_code == 200
    detail = response.json()
    assert detail["outgoing_links"] == ["Required Documents"]

    response = client.get("/admin/audit-log", headers=ADMIN_AUTH)
    assert response.status_code == 200
    actions = [entry["action"] for entry in response.json()]
    assert "upload_note" in actions
    assert "update_metadata" in actions


def test_dashboard_returns_counts_and_breakdowns():
    response = client.get("/dashboard", headers=REVIEWER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert data["approved_notes"] >= 1
    assert data["draft_notes"] >= 1
    assert "notes_by_owner_unit" in data
    assert "notes_by_access_level" in data
    assert len(data["latest_updated_notes"]) >= 1


def test_full_graph_endpoint_returns_nodes_and_edges():
    response = client.get("/graph", headers=USER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert len(data["nodes"]) >= 1
    assert {"id", "label", "metadata", "dangling"}.issubset(data["nodes"][0])
    assert "edges" in data


def test_graph_endpoint_returns_neighbors():
    response = client.get("/graph/FAQ Clinical Research", headers=REVIEWER_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert data["node"] == "FAQ Clinical Research"
    assert "neighbors" in data
    assert "inbound" in data


def test_graph_endpoint_returns_404_for_missing_note():
    response = client.get("/graph/Missing Note", headers=USER_AUTH)
    assert response.status_code == 404
    assert "Note not found" in response.json()["detail"]


def test_unexpected_errors_return_safe_500_message():
    original = service.graph_snapshot

    def broken_graph_snapshot(role: str = "user"):
        raise RuntimeError("sensitive details")

    service.graph_snapshot = broken_graph_snapshot
    safe_client = TestClient(app, raise_server_exceptions=False)
    try:
        response = safe_client.get("/graph", headers=USER_AUTH)
    finally:
        service.graph_snapshot = original

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}


def test_reviewer_can_list_admin_notes_but_cannot_publish():
    response = client.get("/admin/notes", headers=REVIEWER_AUTH)
    assert response.status_code == 200
    assert len(response.json()) >= 1

    response = client.post("/admin/notes/FAQ Clinical Research/approve", headers=REVIEWER_AUTH)
    assert response.status_code == 403


def test_admin_new_endpoints_can_approve_archive_and_rebuild():
    response = client.post("/admin/notes/FAQ Clinical Research/approve", headers=ADMIN_AUTH)
    assert response.status_code == 200
    assert response.json()["approval_status"] == "approved"

    response = client.post("/admin/notes/FAQ Clinical Research/archive", headers=ADMIN_AUTH)
    assert response.status_code == 200
    assert response.json()["approval_status"] == "archived"

    response = client.post("/admin/rebuild-index", headers=ADMIN_AUTH)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "reloaded"
    assert data["notes"] >= 1
    assert data["chunks"] >= 1
    assert "semantic_index" in data


def test_admin_returns_404_for_missing_note():
    response = client.post("/admin/notes/Missing Note/approve", headers=ADMIN_AUTH)
    assert response.status_code == 404
    assert "Note not found" in response.json()["detail"]


def test_admin_returns_400_for_invalid_approval_status():
    response = client.post(
        "/admin/approve/FAQ Clinical Research",
        json={"approval_status": "invalid"},
        headers=ADMIN_AUTH,
    )
    assert response.status_code == 400
    assert "Invalid approval status" in response.json()["detail"]


def test_admin_can_approve_note():
    response = client.post(
        "/admin/approve/FAQ Clinical Research",
        json={"approval_status": "approved"},
        headers=ADMIN_AUTH,
    )
    assert response.status_code == 200
    assert response.json()["approval_status"] == "approved"

    response = client.get("/search", params={"q": "faq clinical research"}, headers=USER_AUTH)
    assert response.status_code == 200
    titles = [item["title"] for item in response.json()]
    assert "FAQ Clinical Research" in titles


def test_unauthenticated_users_cannot_access_admin_endpoints():
    response = client.post("/admin/notes/FAQ Clinical Research/archive")
    assert response.status_code == 401


def test_normal_user_cannot_approve_notes():
    response = client.post("/admin/notes/FAQ Clinical Research/approve", headers=USER_AUTH)
    assert response.status_code == 403
