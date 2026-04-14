from typing import Any

from pydantic import BaseModel, Field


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


class SearchResult(BaseModel):
    title: str
    path: str
    score: float
    preview: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    title: str
    path: str
    line_start: int
    line_end: int
    snippet: str


class AskResponse(BaseModel):
    question: str
    answer: str
    supporting_notes: list[SearchResult]
    related_nodes: list[str]
    citations: list[Citation] = Field(default_factory=list)


class GraphResponse(BaseModel):
    node: str
    neighbors: list[str]
    inbound: list[str]


class AdminNoteSummary(BaseModel):
    title: str
    path: str
    approval_status: str
    access_level: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ApprovalRequest(BaseModel):
    approval_status: str = Field(pattern="^(draft|approved|archived)$")
