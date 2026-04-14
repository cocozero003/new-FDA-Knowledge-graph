from __future__ import annotations

from pathlib import Path

import frontmatter

from app.models.schemas import AdminNoteSummary, AskResponse, SearchResult
from app.services.graph_builder import GraphBuilder
from app.services.retriever import Retriever
from app.services.vault_loader import VaultLoader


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
        self.retriever = Retriever(self.notes)

    def ask(self, question: str, include_drafts: bool = False) -> AskResponse:
        results = self.retriever.search(
            question,
            top_k=self.top_k_retrieval,
            include_drafts=include_drafts,
            public_only=self.public_only,
        )
        citations = self.retriever.build_citations(question, results)
        answer = self._build_grounded_answer(question, results, citations)

        related_nodes: list[str] = []
        if results:
            top_title = results[0].title
            graph_info = self.graph_builder.get_neighbors(top_title, limit=self.top_k_neighbors)
            related_nodes = graph_info["neighbors"] + graph_info["inbound"]
            related_nodes = list(dict.fromkeys(related_nodes))

        return AskResponse(
            question=question,
            answer=answer,
            supporting_notes=results,
            related_nodes=related_nodes,
            citations=citations,
        )

    def search(self, query: str, include_drafts: bool = False) -> list[SearchResult]:
        return self.retriever.search(
            query,
            top_k=self.top_k_retrieval,
            include_drafts=include_drafts,
            public_only=self.public_only,
        )

    def graph_neighbors(self, node: str) -> dict[str, list[str]]:
        return self.graph_builder.get_neighbors(node, limit=self.top_k_neighbors)

    def list_notes(self) -> list[AdminNoteSummary]:
        return [
            AdminNoteSummary(
                title=note.title,
                path=note.path,
                approval_status=note.approval_status,
                access_level=note.access_level,
                metadata=note.metadata,
            )
            for note in self.notes
        ]

    def update_approval_status(self, title: str, approval_status: str) -> AdminNoteSummary:
        match = next((n for n in self.notes if n.title == title), None)
        if match is None:
            raise KeyError(f"Note not found: {title}")

        md_path = Path(match.path)
        post = frontmatter.load(md_path)
        post.metadata["approval_status"] = approval_status
        md_path.write_text(frontmatter.dumps(post), encoding="utf-8")
        self.reload()

        refreshed = next(n for n in self.notes if n.title == title)
        return AdminNoteSummary(
            title=refreshed.title,
            path=refreshed.path,
            approval_status=refreshed.approval_status,
            access_level=refreshed.access_level,
            metadata=refreshed.metadata,
        )

    @staticmethod
    def _build_grounded_answer(question: str, results: list[SearchResult], citations: list) -> str:
        if not results:
            return (
                "ไม่พบข้อมูลที่เกี่ยวข้องในคลัง Obsidian ปัจจุบัน กรุณาเพิ่มโน้ตหรือปรับคำถามให้ตรงกับชื่อเรื่อง "
                "ขั้นตอนบริการ หรือเอกสารที่ใช้จริงมากขึ้น"
            )

        lines: list[str] = [f"สรุปจากโน้ตที่เกี่ยวข้องกับคำถาม: {question}", ""]
        for idx, item in enumerate(results[:3], start=1):
            lines.append(f"{idx}. {item.title}")
            lines.append(f"   ประเด็นสำคัญ: {item.preview}")
            if item.metadata:
                meta_pairs = ", ".join(f"{k}={v}" for k, v in item.metadata.items())
                lines.append(f"   metadata: {meta_pairs}")
            lines.append("")

        if citations:
            lines.append("อ้างอิงจากโน้ต:")
            for cite in citations:
                lines.append(f"- {cite.title} (lines {cite.line_start}-{cite.line_end})")
        lines.append("")
        lines.append("คำตอบนี้สรุปจากเนื้อหาในโน้ตที่ผ่านการอนุมัติแล้ว ควรตรวจทานกับกฎหมาย หลักเกณฑ์ หรือ SOP ฉบับล่าสุดก่อนใช้งานจริง")
        return "\n".join(lines).strip()
