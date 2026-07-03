from typing import Annotated
import json

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import authenticate_user, create_access_token, create_user, get_current_user, require_roles
from app.config import settings
from app.db import get_db, init_db
from app.models.audit import AuditLog
from app.models.user import User
from app.models.schemas import (
    AdminNoteSummary,
    ApprovalRequest,
    AskRequest,
    AskResponse,
    AuditLogEntry,
    DashboardStats,
    ErrorResponse,
    FullGraphResponse,
    GraphResponse,
    HealthResponse,
    LoginRequest,
    NoteMetadataUpdate,
    NoteDetail,
    RegisterRequest,
    RebuildIndexResponse,
    SearchResult,
    TokenResponse,
    UserResponse,
)
from app.services.qa_service import QAService

ERROR_RESPONSES = {
    400: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    500: {"model": ErrorResponse},
}

app = FastAPI(
    title="Obsidian FDA Knowledge Graph API",
    version="1.2.0",
    openapi_tags=[
        {"name": "Health", "description": "Service health and index status."},
        {"name": "Auth", "description": "User registration, login, and current-user APIs."},
        {"name": "Ask", "description": "Grounded Q&A over approved vault notes."},
        {"name": "Search", "description": "TF-IDF note retrieval."},
        {"name": "Notes", "description": "Note discovery and note detail APIs."},
        {"name": "Graph", "description": "Full graph and note neighborhood APIs."},
        {"name": "Dashboard", "description": "Knowledge base operational metrics."},
        {"name": "Admin", "description": "Index and note publishing operations."},
    ],
)
init_db()

allowed_origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

service = QAService(
    vault_path=settings.obsidian_vault_path,
    top_k_retrieval=settings.top_k_retrieval,
    top_k_neighbors=settings.top_k_neighbors,
    public_only=settings.public_only,
)


@app.exception_handler(Exception)
async def unexpected_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return JSONResponse(status_code=500, content=ErrorResponse(detail="Internal server error").model_dump())


def _not_found(exc: KeyError) -> HTTPException:
    return HTTPException(status_code=404, detail=str(exc.args[0]) if exc.args else "Resource not found")


def _bad_request(exc: ValueError) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


def _rebuild_response(status: str) -> RebuildIndexResponse:
    return RebuildIndexResponse(
        status=status,
        notes=len(service.notes),
        nodes=service.graph.number_of_nodes(),
        edges=service.graph.number_of_edges(),
        chunks=len(service.retriever.chunks),
        semantic_index=service.retriever.semantic_available,
        embedding_model=settings.embedding_model_name,
    )


def _log_audit(db: Session, user: User, action: str, note_title: str, old_value, new_value) -> None:
    entry = AuditLog(
        user_email=user.email,
        action=action,
        note_title=note_title,
        old_value=json.dumps(old_value, ensure_ascii=False, default=str) if old_value is not None else None,
        new_value=json.dumps(new_value, ensure_ascii=False, default=str) if new_value is not None else None,
    )
    db.add(entry)
    db.commit()


@app.get("/health", response_model=HealthResponse, responses=ERROR_RESPONSES, tags=["Health"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        notes=len(service.notes),
        nodes=service.graph.number_of_nodes(),
        edges=service.graph.number_of_edges(),
        public_only=settings.public_only,
    )


@app.post("/auth/register", response_model=UserResponse, responses=ERROR_RESPONSES, tags=["Auth"])
def register(payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]) -> UserResponse:
    try:
        return create_user(db, payload.email, payload.password, role="user")
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email is already registered") from exc
    except ValueError as exc:
        raise _bad_request(exc) from exc


@app.post("/auth/login", response_model=TokenResponse, responses=ERROR_RESPONSES, tags=["Auth"])
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    user = authenticate_user(db, payload.email, payload.password)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(subject=user.email, role=user.role)
    return TokenResponse(access_token=token, user=user)


@app.get("/auth/me", response_model=UserResponse, responses=ERROR_RESPONSES, tags=["Auth"])
def me(current_user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
    return current_user


@app.post("/ask", response_model=AskResponse, responses=ERROR_RESPONSES, tags=["Ask"])
def ask_question(payload: AskRequest, current_user: Annotated[User, Depends(get_current_user)]) -> AskResponse:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question must not be empty")
    return service.ask_for_role(
        question,
        role=current_user.role,
        include_drafts=payload.include_drafts,
        answer_mode=payload.answer_mode,
    )


@app.get("/search", response_model=list[SearchResult], responses=ERROR_RESPONSES, tags=["Search"])
def search(
    current_user: Annotated[User, Depends(get_current_user)],
    q: str = Query(..., min_length=1),
    include_drafts: bool = False,
) -> list[SearchResult]:
    return service.search_for_role(q, role=current_user.role, include_drafts=include_drafts)


@app.get("/notes", response_model=list[AdminNoteSummary], responses=ERROR_RESPONSES, tags=["Notes"])
def list_notes(current_user: Annotated[User, Depends(get_current_user)]) -> list[AdminNoteSummary]:
    return service.list_notes(role=current_user.role)


@app.post("/notes/upload", response_model=AdminNoteSummary, responses=ERROR_RESPONSES, tags=["Notes"])
async def upload_note(
    current_user: Annotated[User, Depends(require_roles("admin", "reviewer"))],
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
) -> AdminNoteSummary:
    try:
        content = (await file.read()).decode("utf-8")
        summary, old_value, new_value = service.upload_markdown_note(file.filename or "note.md", content, current_user.role)
        _log_audit(db, current_user, "upload_note", summary.title, old_value, new_value)
        return summary
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="Markdown file must be UTF-8 encoded") from exc
    except ValueError as exc:
        raise _bad_request(exc) from exc
    except KeyError as exc:
        raise _not_found(exc) from exc


@app.get("/notes/{note_id}", response_model=NoteDetail, responses=ERROR_RESPONSES, tags=["Notes"])
def get_note(note_id: str, current_user: Annotated[User, Depends(get_current_user)]) -> NoteDetail:
    try:
        return service.get_note(note_id, role=current_user.role)
    except KeyError as exc:
        raise _not_found(exc) from exc


@app.patch("/notes/{note_title}/metadata", response_model=AdminNoteSummary, responses=ERROR_RESPONSES, tags=["Notes"])
def update_note_metadata(
    note_title: str,
    payload: NoteMetadataUpdate,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> AdminNoteSummary:
    try:
        summary, old_value, new_value = service.update_note_metadata(note_title, payload)
        _log_audit(db, current_user, "update_metadata", summary.title, old_value, new_value)
        return summary
    except KeyError as exc:
        raise _not_found(exc) from exc
    except ValueError as exc:
        raise _bad_request(exc) from exc


@app.get("/graph", response_model=FullGraphResponse, responses=ERROR_RESPONSES, tags=["Graph"])
def graph(current_user: Annotated[User, Depends(get_current_user)]) -> FullGraphResponse:
    return service.graph_snapshot(role=current_user.role)


@app.get("/graph/{note_title}", response_model=GraphResponse, responses=ERROR_RESPONSES, tags=["Graph"])
def graph_neighbors(note_title: str, current_user: Annotated[User, Depends(get_current_user)]) -> GraphResponse:
    try:
        info = service.graph_neighbors(note_title, role=current_user.role)
        return GraphResponse(node=note_title, neighbors=info["neighbors"], inbound=info["inbound"])
    except KeyError as exc:
        raise _not_found(exc) from exc


@app.get("/dashboard", response_model=DashboardStats, responses=ERROR_RESPONSES, tags=["Dashboard"])
def dashboard(current_user: Annotated[User, Depends(get_current_user)]) -> DashboardStats:
    return service.dashboard_stats(role=current_user.role)


@app.post("/admin/rebuild-index", response_model=RebuildIndexResponse, responses=ERROR_RESPONSES, tags=["Admin"])
def admin_rebuild_index(
    current_user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> RebuildIndexResponse:
    service.reload()
    response = _rebuild_response("reloaded")
    _log_audit(db, current_user, "rebuild_index", "*", None, response.model_dump())
    return response


@app.post(
    "/admin/notes/{note_title}/approve",
    response_model=AdminNoteSummary,
    responses=ERROR_RESPONSES,
    tags=["Admin"],
)
def admin_approve_note(
    note_title: str,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> AdminNoteSummary:
    try:
        old_value = service.get_note(note_title, role="admin").metadata
        summary = service.update_approval_status(note_title, "approved")
        _log_audit(db, current_user, "approve_note", summary.title, old_value, summary.metadata)
        return summary
    except KeyError as exc:
        raise _not_found(exc) from exc
    except ValueError as exc:
        raise _bad_request(exc) from exc


@app.post(
    "/admin/notes/{note_title}/archive",
    response_model=AdminNoteSummary,
    responses=ERROR_RESPONSES,
    tags=["Admin"],
)
def admin_archive_note(
    note_title: str,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> AdminNoteSummary:
    try:
        old_value = service.get_note(note_title, role="admin").metadata
        summary = service.update_approval_status(note_title, "archived")
        _log_audit(db, current_user, "archive_note", summary.title, old_value, summary.metadata)
        return summary
    except KeyError as exc:
        raise _not_found(exc) from exc
    except ValueError as exc:
        raise _bad_request(exc) from exc


@app.get("/admin/audit-log", response_model=list[AuditLogEntry], responses=ERROR_RESPONSES, tags=["Admin"])
def audit_log(
    _: Annotated[User, Depends(require_roles("admin", "reviewer"))],
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(100, ge=1, le=500),
) -> list[AuditLogEntry]:
    return list(db.scalars(select(AuditLog).order_by(desc(AuditLog.timestamp)).limit(limit)))


# Backward-compatible routes retained for existing clients.
@app.post("/reload", response_model=RebuildIndexResponse, include_in_schema=False)
def reload_index(
    current_user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> RebuildIndexResponse:
    service.reload()
    response = _rebuild_response("reloaded")
    _log_audit(db, current_user, "rebuild_index", "*", None, response.model_dump())
    return response


@app.get("/admin/notes", response_model=list[AdminNoteSummary], include_in_schema=False)
def admin_list_notes(current_user: Annotated[User, Depends(require_roles("admin", "reviewer"))]) -> list[AdminNoteSummary]:
    return service.list_notes(role=current_user.role)


@app.post("/admin/approve/{title}", response_model=AdminNoteSummary, include_in_schema=False)
def admin_update_note(
    title: str,
    payload: ApprovalRequest,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    db: Annotated[Session, Depends(get_db)],
) -> AdminNoteSummary:
    try:
        old_value = service.get_note(title, role="admin").metadata
        summary = service.update_approval_status(title, payload.approval_status)
        _log_audit(db, current_user, "update_approval_status", summary.title, old_value, summary.metadata)
        return summary
    except KeyError as exc:
        raise _not_found(exc) from exc
    except ValueError as exc:
        raise _bad_request(exc) from exc
