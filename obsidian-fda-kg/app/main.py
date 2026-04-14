from fastapi import FastAPI, HTTPException, Query

from app.config import settings
from app.models.schemas import (
    AdminNoteSummary,
    ApprovalRequest,
    AskRequest,
    AskResponse,
    GraphResponse,
    SearchResult,
)
from app.services.qa_service import QAService

app = FastAPI(title="Obsidian FDA Knowledge Graph API", version="1.1.0")
service = QAService(
    vault_path=settings.obsidian_vault_path,
    top_k_retrieval=settings.top_k_retrieval,
    top_k_neighbors=settings.top_k_neighbors,
    public_only=settings.public_only,
)


@app.get("/health")
def health() -> dict[str, str | int | bool]:
    return {
        "status": "ok",
        "notes": len(service.notes),
        "nodes": service.graph.number_of_nodes(),
        "edges": service.graph.number_of_edges(),
        "public_only": settings.public_only,
    }


@app.post("/ask", response_model=AskResponse)
def ask_question(payload: AskRequest) -> AskResponse:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question must not be empty")
    return service.ask(question, include_drafts=payload.include_drafts)


@app.get("/search", response_model=list[SearchResult])
def search(q: str = Query(..., min_length=1), include_drafts: bool = False) -> list[SearchResult]:
    return service.search(q, include_drafts=include_drafts)


@app.get("/graph/{node}", response_model=GraphResponse)
def graph_neighbors(node: str) -> GraphResponse:
    info = service.graph_neighbors(node)
    return GraphResponse(node=node, neighbors=info["neighbors"], inbound=info["inbound"])


@app.post("/reload")
def reload_index() -> dict[str, str | int]:
    service.reload()
    return {
        "status": "reloaded",
        "notes": len(service.notes),
        "nodes": service.graph.number_of_nodes(),
        "edges": service.graph.number_of_edges(),
    }


@app.get("/admin/notes", response_model=list[AdminNoteSummary])
def admin_list_notes() -> list[AdminNoteSummary]:
    return service.list_notes()


@app.post("/admin/approve/{title}", response_model=AdminNoteSummary)
def admin_update_note(title: str, payload: ApprovalRequest) -> AdminNoteSummary:
    try:
        return service.update_approval_status(title, payload.approval_status)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
