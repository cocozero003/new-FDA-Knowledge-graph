from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import re
import unicodedata

import frontmatter

from app.config import settings
from app.models.schemas import (
    AdminNoteSummary,
    AnswerMode,
    AskResponse,
    Citation,
    DashboardStats,
    FullGraphResponse,
    GraphEdge,
    GraphNode,
    NoteDetail,
    NoteMetadataUpdate,
    NoteModel,
    SearchResult,
)
from app.services.graph_builder import GraphBuilder
from app.services.llm_provider import INSUFFICIENT_EVIDENCE_MESSAGE, LLMContext, get_llm_provider
from app.services.retriever import Retriever
from app.services.vault_loader import VaultLoader


VALID_APPROVAL_STATUSES = {"draft", "approved", "archived"}
VALID_ACCESS_LEVELS = {"public", "internal", "restricted"}
TOKEN_PATTERN = re.compile(r"[\w\u0E00-\u0E7F]+", re.UNICODE)


class QAService:
    def __init__(self, vault_path: str, top_k_retrieval: int = 5, top_k_neighbors: int = 10, public_only: bool = False):
        self.vault_path = vault_path
        self.top_k_retrieval = top_k_retrieval
        self.top_k_neighbors = top_k_neighbors
        self.public_only = public_only
        self.reload()

    def reload(self) -> None:
        self.loader = VaultLoader(self.vault_path)
        self.notes = self.loader.load_notes()
        self.graph_builder = GraphBuilder(self.notes)
        self.graph = self.graph_builder.build()
        self.retriever = Retriever(
            self.notes,
            graph_neighbors=self._graph_neighbor_map(),
            embedding_model_name=settings.embedding_model_name,
            vector_index_path=settings.vector_index_path,
            chunk_size_lines=settings.chunk_size_lines,
            chunk_overlap_lines=settings.chunk_overlap_lines,
        )

    def ask(self, question: str, include_drafts: bool = False) -> AskResponse:
        return self.ask_for_role(question, role="user", include_drafts=include_drafts)

    def ask_for_role(
        self,
        question: str,
        role: str,
        include_drafts: bool = False,
        answer_mode: AnswerMode = "extractive",
    ) -> AskResponse:
        include_drafts = include_drafts and role in {"reviewer", "admin"}
        results = self.retriever.search(
            question,
            top_k=self.top_k_retrieval,
            include_drafts=include_drafts,
            public_only=self.public_only,
            allowed_access_levels=self._allowed_access_levels(role),
        )
        citations = self.retriever.build_citations(question, results)
        if self._should_refuse_generated_answer(question, results, citations, answer_mode):
            answer = INSUFFICIENT_EVIDENCE_MESSAGE
            results = []
            citations = []
        else:
            answer = self._answer(question, results, citations, answer_mode)

        related_nodes: list[str] = []
        if results:
            top_title = results[0].title
            graph_info = self.graph_builder.get_neighbors(top_title, limit=self.top_k_neighbors)
            related_nodes = graph_info["neighbors"] + graph_info["inbound"]
            related_nodes = list(dict.fromkeys(related_nodes))

        return AskResponse(
            question=question,
            answer=answer,
            answer_mode=answer_mode if answer_mode == "generated" and settings.enable_llm_answers else "extractive",
            supporting_notes=results,
            related_nodes=related_nodes,
            citations=citations,
        )

    def search(self, query: str, include_drafts: bool = False) -> list[SearchResult]:
        return self.search_for_role(query, role="user", include_drafts=include_drafts)

    def search_for_role(self, query: str, role: str, include_drafts: bool = False) -> list[SearchResult]:
        include_drafts = include_drafts and role in {"reviewer", "admin"}
        return self.retriever.search(
            query,
            top_k=self.top_k_retrieval,
            include_drafts=include_drafts,
            public_only=self.public_only,
            allowed_access_levels=self._allowed_access_levels(role),
        )

    def list_notes(self, role: str = "user") -> list[AdminNoteSummary]:
        return [self._note_summary(note) for note in self._visible_notes(role)]

    def get_note(self, note_id: str, role: str = "user") -> NoteDetail:
        note = self._find_note(note_id)
        if note is None or not self._can_view_note(note, role):
            raise KeyError(f"Note not found: {note_id}")

        return NoteDetail(
            id=note.title,
            title=note.title,
            path=note.path,
            content=note.content,
            links=note.links,
            outgoing_links=note.links,
            incoming_links=sorted(str(item) for item in self.graph.predecessors(note.title)),
            approval_status=note.approval_status,
            access_level=note.access_level,
            metadata=note.metadata,
            updated_at=self._updated_at(note),
        )

    def upload_markdown_note(self, filename: str, content: str, role: str) -> tuple[AdminNoteSummary, str | None, str]:
        if not filename.lower().endswith(".md"):
            raise ValueError("Only .md Markdown files are supported")
        post = frontmatter.loads(content)
        metadata = dict(post.metadata)
        title = str(metadata.get("title") or Path(filename).stem).strip()
        if not title:
            raise ValueError("Note title could not be determined")

        approval_status = str(metadata.get("approval_status", "draft")).strip().lower()
        if role != "admin":
            approval_status = "draft"
        if approval_status not in VALID_APPROVAL_STATUSES:
            raise ValueError(f"Invalid approval status: {approval_status}")
        metadata["approval_status"] = approval_status
        metadata["title"] = title
        metadata["access_level"] = str(metadata.get("access_level", "internal")).strip().lower()

        safe_name = self._safe_filename(filename, title)
        vault_path = Path(self.vault_path)
        vault_path.mkdir(parents=True, exist_ok=True)
        target = vault_path / safe_name
        old_value = target.read_text(encoding="utf-8") if target.exists() else None

        post.metadata = metadata
        target.write_text(frontmatter.dumps(post), encoding="utf-8")
        self.reload()
        uploaded = self._find_note(title)
        if uploaded is None:
            raise KeyError(f"Note not found after upload: {title}")
        return self._note_summary(uploaded), old_value, target.read_text(encoding="utf-8")

    def update_note_metadata(self, title: str, update: NoteMetadataUpdate) -> tuple[AdminNoteSummary, dict, dict]:
        note = self._find_note(title)
        if note is None:
            raise KeyError(f"Note not found: {title}")

        md_path = Path(note.path)
        post = frontmatter.load(md_path)
        old_metadata = dict(post.metadata)
        new_metadata = dict(old_metadata)
        patch = update.model_dump(exclude_none=True)
        if not patch:
            raise ValueError("No metadata fields provided")

        if "approval_status" in patch:
            status = str(patch["approval_status"]).strip().lower()
            if status not in VALID_APPROVAL_STATUSES:
                raise ValueError(f"Invalid approval status: {status}")
            new_metadata["approval_status"] = status
        if "access_level" in patch:
            access_level = str(patch["access_level"]).strip().lower()
            if access_level not in VALID_ACCESS_LEVELS:
                raise ValueError(f"Invalid access level: {access_level}")
            new_metadata["access_level"] = access_level
        for field in ("owner_unit", "type"):
            if field in patch:
                new_metadata[field] = str(patch[field]).strip()

        post.metadata = new_metadata
        md_path.write_text(frontmatter.dumps(post), encoding="utf-8")
        self.reload()
        refreshed = self._find_note(title)
        if refreshed is None:
            raise KeyError(f"Note not found after metadata update: {title}")
        return self._note_summary(refreshed), old_metadata, new_metadata

    def dashboard_stats(self, role: str = "user") -> DashboardStats:
        notes = self._visible_notes(role)
        approval_counts = Counter(note.approval_status for note in notes)
        owner_counts = Counter(str(note.metadata.get("owner_unit", "Unassigned")) for note in notes)
        access_counts = Counter(note.access_level for note in notes)
        latest = sorted(notes, key=lambda note: self._updated_at(note) or datetime.min.replace(tzinfo=timezone.utc), reverse=True)[:5]
        return DashboardStats(
            approved_notes=approval_counts.get("approved", 0),
            draft_notes=approval_counts.get("draft", 0),
            archived_notes=approval_counts.get("archived", 0),
            notes_by_owner_unit=dict(owner_counts),
            notes_by_access_level=dict(access_counts),
            latest_updated_notes=[self._note_summary(note) for note in latest],
        )

    def graph_snapshot(self, role: str = "user") -> FullGraphResponse:
        visible_titles = {note.title for note in self._visible_notes(role)}
        visible_dangling_nodes = {
            target
            for source, target in self.graph.edges()
            if source in visible_titles and bool(self.graph.nodes.get(target, {}).get("dangling", False))
        }
        visible_nodes = {
            node
            for node, data in self.graph.nodes(data=True)
            if str(node) in visible_titles or node in visible_dangling_nodes
        }
        return FullGraphResponse(
            nodes=[
                GraphNode(
                    id=str(node),
                    label=str(node),
                    path=data.get("path"),
                    metadata=data.get("metadata") or {},
                    dangling=bool(data.get("dangling", False)),
                )
                for node, data in sorted(self.graph.nodes(data=True), key=lambda item: str(item[0]).lower())
                if node in visible_nodes
            ],
            edges=[
                GraphEdge(source=str(source), target=str(target))
                for source, target in sorted(
                    self.graph.edges(),
                    key=lambda edge: (str(edge[0]).lower(), str(edge[1]).lower()),
                )
                if source in visible_nodes and target in visible_nodes
            ],
        )

    def graph_neighbors(self, node: str, role: str = "user") -> dict[str, list[str]]:
        if node not in self.graph or not self._can_view_title(node, role):
            raise KeyError(f"Note not found: {node}")
        info = self.graph_builder.get_neighbors(node, limit=self.top_k_neighbors)
        return {
            "neighbors": [title for title in info["neighbors"] if self._can_view_title(title, role)],
            "inbound": [title for title in info["inbound"] if self._can_view_title(title, role)],
        }

    def update_approval_status(self, title: str, approval_status: str) -> AdminNoteSummary:
        approval_status = approval_status.strip().lower()
        if approval_status not in VALID_APPROVAL_STATUSES:
            valid_values = ", ".join(sorted(VALID_APPROVAL_STATUSES))
            raise ValueError(f"Invalid approval status '{approval_status}'. Expected one of: {valid_values}")

        match = self._find_note(title)
        if match is None:
            raise KeyError(f"Note not found: {title}")

        md_path = Path(match.path)
        post = frontmatter.load(md_path)
        post.metadata["approval_status"] = approval_status
        md_path.write_text(frontmatter.dumps(post), encoding="utf-8")
        self.reload()

        refreshed = self._find_note(title)
        if refreshed is None:
            raise KeyError(f"Note not found after reload: {title}")
        return self._note_summary(refreshed)

    def _find_note(self, note_id: str) -> NoteModel | None:
        normalized = note_id.strip().lower()
        return next(
            (
                note
                for note in self.notes
                if note.title.lower() == normalized or Path(note.path).stem.lower() == normalized
            ),
            None,
        )

    def _graph_neighbor_map(self) -> dict[str, set[str]]:
        neighbor_map: dict[str, set[str]] = {}
        for node in self.graph.nodes:
            related = set(self.graph.successors(node)) | set(self.graph.predecessors(node))
            neighbor_map[str(node)] = {str(item) for item in related}
        return neighbor_map

    def _visible_notes(self, role: str) -> list[NoteModel]:
        return [note for note in self.notes if self._can_view_note(note, role)]

    def _can_view_title(self, title: str, role: str) -> bool:
        note = self._find_note(title)
        if note is None:
            return bool(self.graph.nodes.get(title, {}).get("dangling", False))
        return self._can_view_note(note, role)

    def _can_view_note(self, note: NoteModel, role: str) -> bool:
        if role in {"reviewer", "admin"}:
            return True
        return note.approval_status == "approved" and note.access_level in {"public", "internal"}

    @staticmethod
    def _allowed_access_levels(role: str) -> set[str] | None:
        if role in {"reviewer", "admin"}:
            return None
        return {"public", "internal"}

    @staticmethod
    def _note_summary(note: NoteModel) -> AdminNoteSummary:
        return AdminNoteSummary(
            id=note.title,
            title=note.title,
            path=note.path,
            approval_status=note.approval_status,
            access_level=note.access_level,
            metadata=note.metadata,
            updated_at=QAService._updated_at(note),
        )

    @staticmethod
    def _updated_at(note: NoteModel) -> datetime | None:
        try:
            return datetime.fromtimestamp(Path(note.path).stat().st_mtime, tz=timezone.utc)
        except OSError:
            return None

    @staticmethod
    def _safe_filename(filename: str, title: str) -> str:
        candidate = Path(filename).name or f"{title}.md"
        if not candidate.lower().endswith(".md"):
            candidate = f"{candidate}.md"
        stem = unicodedata.normalize("NFKC", Path(candidate).stem)
        safe_stem = re.sub(r"[^A-Za-z0-9\u0E00-\u0E7F _.-]+", "-", stem).strip(" .-_")
        if not safe_stem:
            safe_stem = re.sub(r"[^A-Za-z0-9\u0E00-\u0E7F _.-]+", "-", title).strip(" .-_") or "note"
        return f"{safe_stem}.md"

    def _answer(self, question: str, results: list[SearchResult], citations: list, answer_mode: AnswerMode) -> str:
        if answer_mode != "generated":
            return self._build_grounded_answer(question, results, citations)
        if not settings.enable_llm_answers:
            return self._build_grounded_answer(question, results, citations)
        if not results or not citations:
            return INSUFFICIENT_EVIDENCE_MESSAGE
        if not self.retriever.semantic_available and not self._has_lexical_support(question, results, citations):
            return INSUFFICIENT_EVIDENCE_MESSAGE

        try:
            answer = get_llm_provider().generate(LLMContext(question=question, results=results, citations=citations))
        except Exception:
            return self._build_grounded_answer(question, results, citations)
        return self._ensure_citations(answer, citations)

    def _should_refuse_generated_answer(
        self,
        question: str,
        results: list[SearchResult],
        citations: list[Citation],
        answer_mode: AnswerMode,
    ) -> bool:
        if answer_mode != "generated" or not settings.enable_llm_answers:
            return False
        if not results or not citations:
            return True
        return not self.retriever.semantic_available and not self._has_lexical_support(question, results, citations)

    @staticmethod
    def _has_lexical_support(question: str, results: list[SearchResult], citations: list[Citation]) -> bool:
        terms = [term.lower() for term in TOKEN_PATTERN.findall(question) if len(term.strip()) >= 3]
        if not terms:
            return bool(results and citations)
        evidence = " ".join(
            [item.title + " " + item.preview for item in results]
            + [citation.title + " " + citation.snippet for citation in citations]
        ).lower()
        return any(term in evidence for term in terms)

    @staticmethod
    def _ensure_citations(answer: str, citations: list[Citation]) -> str:
        if not citations:
            return INSUFFICIENT_EVIDENCE_MESSAGE
        if any(f"[{idx}]" in answer for idx in range(1, len(citations) + 1)):
            return answer
        citation_lines = ["", "Citations:"]
        for idx, citation in enumerate(citations, start=1):
            citation_lines.append(f"[{idx}] {citation.title}, lines {citation.line_start}-{citation.line_end}")
        return answer.rstrip() + "\n" + "\n".join(citation_lines)

    @staticmethod
    def _build_grounded_answer(question: str, results: list[SearchResult], citations: list) -> str:
        if not results:
            return (
                "No relevant approved notes were found in the current vault. "
                "Try a more specific question or add approved notes that cover this topic."
            )

        lines: list[str] = [f"Summary from notes related to: {question}", ""]
        for idx, item in enumerate(results[:3], start=1):
            lines.append(f"{idx}. {item.title}")
            lines.append(f"   Key point: {item.preview}")
            if item.metadata:
                meta_pairs = ", ".join(f"{key}={value}" for key, value in item.metadata.items())
                lines.append(f"   metadata: {meta_pairs}")
            lines.append("")

        if citations:
            lines.append("Citations:")
            for cite in citations:
                lines.append(f"- {cite.title} (lines {cite.line_start}-{cite.line_end})")
        lines.append("")
        lines.append("This answer is grounded in approved vault notes. Confirm against current laws, rules, or SOPs before operational use.")
        return "\n".join(lines).strip()
