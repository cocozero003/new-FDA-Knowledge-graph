from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    detail: str


class HealthResponse(BaseModel):
    status: str
    notes: int
    nodes: int
    edges: int
    public_only: bool


class RebuildIndexResponse(BaseModel):
    status: str
    notes: int
    nodes: int
    edges: int
    chunks: int | None = None
    semantic_index: bool | None = None
    embedding_model: str | None = None


UserRole = Literal["user", "reviewer", "admin"]
AnswerMode = Literal["extractive", "generated"]


class RegisterRequest(BaseModel):
    email: str
    password: str = Field(min_length=8)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class NoteModel(BaseModel):
    title: str
    path: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    links: list[str] = Field(default_factory=list)
    approval_status: str = "approved"
    access_level: str = "internal"


class AskRequest(BaseModel):
    question: str
    include_drafts: bool = False
    answer_mode: AnswerMode = "extractive"


class SearchResult(BaseModel):
    title: str
    path: str
    score: float
    preview: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    note_id: str | None = None
    chunk_id: str | None = None
    line_start: int | None = None
    line_end: int | None = None
    retrieval_mode: str | None = None


class Citation(BaseModel):
    title: str
    path: str
    line_start: int
    line_end: int
    snippet: str


class AskResponse(BaseModel):
    question: str
    answer: str
    answer_mode: AnswerMode = "extractive"
    supporting_notes: list[SearchResult]
    related_nodes: list[str]
    citations: list[Citation] = Field(default_factory=list)


class GraphResponse(BaseModel):
    node: str
    neighbors: list[str]
    inbound: list[str]


class GraphNode(BaseModel):
    id: str
    label: str
    path: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    dangling: bool = False


class GraphEdge(BaseModel):
    source: str
    target: str


class FullGraphResponse(BaseModel):
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class AdminNoteSummary(BaseModel):
    id: str
    title: str
    path: str
    approval_status: str
    access_level: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime | None = None


class NoteDetail(AdminNoteSummary):
    content: str
    links: list[str] = Field(default_factory=list)
    outgoing_links: list[str] = Field(default_factory=list)
    incoming_links: list[str] = Field(default_factory=list)


class ApprovalRequest(BaseModel):
    approval_status: str


class NoteMetadataUpdate(BaseModel):
    approval_status: str | None = None
    access_level: str | None = None
    owner_unit: str | None = None
    type: str | None = None


class AuditLogEntry(BaseModel):
    id: int
    user_email: str
    action: str
    note_title: str
    old_value: str | None = None
    new_value: str | None = None
    timestamp: datetime

    model_config = {"from_attributes": True}


class DashboardStats(BaseModel):
    approved_notes: int
    draft_notes: int
    archived_notes: int
    notes_by_owner_unit: dict[str, int]
    notes_by_access_level: dict[str, int]
    latest_updated_notes: list[AdminNoteSummary]
