from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models.schemas import Citation, NoteModel, SearchResult

TOKEN_PATTERN = re.compile(r"[\w\u0E00-\u0E7F]+", re.UNICODE)


@dataclass(frozen=True)
class NoteChunk:
    note_id: str
    title: str
    path: str
    chunk_id: str
    content: str
    metadata: dict[str, Any]
    approval_status: str
    access_level: str
    line_start: int
    line_end: int

    @property
    def searchable_text(self) -> str:
        metadata_text = " ".join(f"{key} {value}" for key, value in self.metadata.items())
        return f"{self.title}\n{metadata_text}\n{self.content}"


class SemanticIndex:
    def __init__(self, chunks: list[NoteChunk], model_name: str, index_path: str):
        self.chunks = chunks
        self.model_name = model_name
        self.index_dir = Path(index_path)
        self.index_file = self.index_dir / "chunks.faiss"
        self.metadata_file = self.index_dir / "chunks.json"
        self.available = False
        self.error: str | None = None
        self.model = None
        self.index = None
        self._faiss = None
        self._initialize()

    def search(self, query: str, limit: int) -> dict[int, float]:
        if not self.available or self.model is None or self.index is None or self._faiss is None:
            return {}
        query_embedding = self.model.encode([query], convert_to_numpy=True, normalize_embeddings=True)
        scores, indices = self.index.search(query_embedding.astype("float32"), min(limit, len(self.chunks)))
        results: dict[int, float] = {}
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0:
                continue
            results[int(idx)] = max(float(score), 0.0)
        return results

    def _initialize(self) -> None:
        if not self.chunks:
            return

        try:
            import faiss  # type: ignore
            from sentence_transformers import SentenceTransformer  # type: ignore

            self._faiss = faiss
            self.model = SentenceTransformer(self.model_name)
            signature = self._signature()

            if self.index_file.exists() and self.metadata_file.exists():
                stored = json.loads(self.metadata_file.read_text(encoding="utf-8"))
                if stored.get("signature") == signature and stored.get("model_name") == self.model_name:
                    self.index = faiss.read_index(str(self.index_file))
                    self.available = True
                    return

            embeddings = self.model.encode(
                [chunk.searchable_text for chunk in self.chunks],
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            ).astype("float32")

            index = faiss.IndexFlatIP(embeddings.shape[1])
            index.add(embeddings)
            self.index_dir.mkdir(parents=True, exist_ok=True)
            faiss.write_index(index, str(self.index_file))
            self.metadata_file.write_text(
                json.dumps(
                    {
                        "signature": signature,
                        "model_name": self.model_name,
                        "chunks": [self._chunk_record(chunk) for chunk in self.chunks],
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            self.index = index
            self.available = True
        except Exception as exc:  # pragma: no cover - environment-dependent fallback
            self.available = False
            self.error = str(exc)
            self.model = None
            self.index = None

    def _signature(self) -> str:
        payload = [
            {
                "chunk_id": chunk.chunk_id,
                "title": chunk.title,
                "path": chunk.path,
                "content": chunk.content,
                "line_start": chunk.line_start,
                "line_end": chunk.line_end,
                "metadata": chunk.metadata,
            }
            for chunk in self.chunks
        ]
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    @staticmethod
    def _chunk_record(chunk: NoteChunk) -> dict[str, Any]:
        return {
            "note_id": chunk.note_id,
            "title": chunk.title,
            "chunk_id": chunk.chunk_id,
            "content": chunk.content,
            "metadata": chunk.metadata,
            "line_start": chunk.line_start,
            "line_end": chunk.line_end,
        }


class Retriever:
    def __init__(
        self,
        notes: list[NoteModel],
        graph_neighbors: dict[str, set[str]] | None = None,
        embedding_model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        vector_index_path: str = ".vector_index",
        chunk_size_lines: int = 24,
        chunk_overlap_lines: int = 4,
    ):
        self.notes = notes
        self.graph_neighbors = graph_neighbors or {}
        self.chunks = self._chunk_notes(notes, chunk_size_lines, chunk_overlap_lines)
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            analyzer="char_wb",
            min_df=1,
        )
        self.documents = [chunk.searchable_text for chunk in self.chunks]
        self.matrix = self.vectorizer.fit_transform(self.documents) if self.documents else None
        self.semantic_index = SemanticIndex(self.chunks, embedding_model_name, vector_index_path)

    @property
    def semantic_available(self) -> bool:
        return self.semantic_index.available

    def search(
        self,
        query: str,
        top_k: int = 5,
        include_drafts: bool = False,
        public_only: bool = False,
        allowed_access_levels: set[str] | None = None,
    ) -> list[SearchResult]:
        if not self.chunks or self.matrix is None:
            return []

        visible_indices = [
            idx
            for idx, chunk in enumerate(self.chunks)
            if self._is_visible(chunk, include_drafts, public_only, allowed_access_levels)
        ]
        if not visible_indices:
            return []

        keyword_scores = self._keyword_scores(query)
        if self.semantic_available:
            semantic_scores = self.semantic_index.search(query, limit=max(top_k * 8, 20))
            scores = self._hybrid_scores(keyword_scores, semantic_scores, visible_indices)
            retrieval_mode = "hybrid"
        else:
            scores = {idx: keyword_scores[idx] for idx in visible_indices if keyword_scores[idx] > 0}
            retrieval_mode = "tfidf"

        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        results: list[SearchResult] = []
        seen_chunks: set[str] = set()
        for idx, score in ranked:
            if score <= 0:
                continue
            chunk = self.chunks[idx]
            if chunk.chunk_id in seen_chunks:
                continue
            seen_chunks.add(chunk.chunk_id)
            results.append(self._search_result(chunk, score, retrieval_mode))
            if len(results) >= top_k:
                break
        return results

    def build_citations(self, query: str, results: list[SearchResult], limit: int = 3) -> list[Citation]:
        citations: list[Citation] = []
        chunk_map = {chunk.chunk_id: chunk for chunk in self.chunks}
        query_terms = self._query_terms(query)
        for item in results[:limit]:
            chunk = chunk_map.get(item.chunk_id or "")
            if chunk is not None:
                citations.append(self._chunk_citation(chunk, query_terms))
                continue
            note = next((note for note in self.notes if Path(note.path).resolve() == Path(item.path).resolve()), None)
            if note is not None:
                citations.append(self._best_note_citation(note, query_terms))
        return citations

    def _keyword_scores(self, query: str) -> np.ndarray:
        query_vec = self.vectorizer.transform([query])
        return cosine_similarity(query_vec, self.matrix).flatten()

    def _hybrid_scores(
        self,
        keyword_scores: np.ndarray,
        semantic_scores: dict[int, float],
        visible_indices: list[int],
    ) -> dict[int, float]:
        seed_titles = self._seed_titles(keyword_scores, semantic_scores, visible_indices)
        scores: dict[int, float] = {}
        for idx in visible_indices:
            semantic = semantic_scores.get(idx, 0.0)
            keyword = float(keyword_scores[idx])
            graph_boost = self._graph_boost(self.chunks[idx].title, seed_titles)
            scores[idx] = (0.5 * semantic) + (0.3 * keyword) + (0.2 * graph_boost)
        return scores

    def _seed_titles(self, keyword_scores: np.ndarray, semantic_scores: dict[int, float], visible_indices: list[int]) -> set[str]:
        keyword_ranked = sorted(visible_indices, key=lambda idx: float(keyword_scores[idx]), reverse=True)[:3]
        semantic_ranked = [idx for idx, _ in sorted(semantic_scores.items(), key=lambda item: item[1], reverse=True)[:3]]
        return {self.chunks[idx].title for idx in keyword_ranked + semantic_ranked if idx < len(self.chunks)}

    def _graph_boost(self, title: str, seed_titles: set[str]) -> float:
        if title in seed_titles:
            return 1.0
        related = self.graph_neighbors.get(title, set())
        return 1.0 if related.intersection(seed_titles) else 0.0

    @staticmethod
    def _chunk_notes(notes: list[NoteModel], chunk_size_lines: int, chunk_overlap_lines: int) -> list[NoteChunk]:
        chunks: list[NoteChunk] = []
        chunk_size_lines = max(chunk_size_lines, 1)
        chunk_overlap_lines = max(min(chunk_overlap_lines, chunk_size_lines - 1), 0)
        step = max(chunk_size_lines - chunk_overlap_lines, 1)

        for note in notes:
            lines = note.content.splitlines() or [note.content]
            chunk_no = 0
            for start in range(0, len(lines), step):
                end = min(start + chunk_size_lines, len(lines))
                content = "\n".join(lines[start:end]).strip()
                if not content:
                    continue
                chunk_no += 1
                chunks.append(
                    NoteChunk(
                        note_id=note.title,
                        title=note.title,
                        path=note.path,
                        chunk_id=f"{note.title}::{chunk_no}",
                        content=content,
                        metadata=note.metadata,
                        approval_status=note.approval_status,
                        access_level=note.access_level,
                        line_start=start + 1,
                        line_end=end,
                    )
                )
                if end >= len(lines):
                    break
        return chunks

    @staticmethod
    def _is_visible(
        chunk: NoteChunk,
        include_drafts: bool,
        public_only: bool,
        allowed_access_levels: set[str] | None,
    ) -> bool:
        if not include_drafts and chunk.approval_status != "approved":
            return False
        if public_only and chunk.access_level != "public":
            return False
        if allowed_access_levels is not None and chunk.access_level not in allowed_access_levels:
            return False
        return True

    @staticmethod
    def _search_result(chunk: NoteChunk, score: float, retrieval_mode: str) -> SearchResult:
        return SearchResult(
            note_id=chunk.note_id,
            title=chunk.title,
            path=chunk.path,
            chunk_id=chunk.chunk_id,
            score=round(float(score), 4),
            preview=Retriever._preview(chunk.content),
            metadata=chunk.metadata,
            line_start=chunk.line_start,
            line_end=chunk.line_end,
            retrieval_mode=retrieval_mode,
        )

    @staticmethod
    def _query_terms(query: str) -> list[str]:
        return [term.lower() for term in TOKEN_PATTERN.findall(query) if len(term.strip()) >= 2]

    def _chunk_citation(self, chunk: NoteChunk, query_terms: list[str]) -> Citation:
        lines = chunk.content.splitlines() or [chunk.content]
        best_idx = self._best_line_index(lines, query_terms)
        local_start = max(0, best_idx - 1)
        local_end = min(len(lines) - 1, best_idx + 1)
        snippet = "\n".join(lines[local_start : local_end + 1]).strip()
        return Citation(
            title=chunk.title,
            path=chunk.path,
            line_start=chunk.line_start + local_start,
            line_end=chunk.line_start + local_end,
            snippet=snippet,
        )

    def _best_note_citation(self, note: NoteModel, query_terms: list[str]) -> Citation:
        lines = note.content.splitlines() or [note.content]
        best_idx = self._best_line_index(lines, query_terms)
        start = max(0, best_idx - 1)
        end = min(len(lines) - 1, best_idx + 1)
        snippet = "\n".join(lines[start : end + 1]).strip()
        return Citation(title=note.title, path=note.path, line_start=start + 1, line_end=end + 1, snippet=snippet)

    def _best_line_index(self, lines: list[str], query_terms: list[str]) -> int:
        best_idx = 0
        best_score = -1
        for idx, line in enumerate(lines):
            score = self._line_score(line, query_terms)
            if score > best_score:
                best_score = score
                best_idx = idx
        return best_idx

    @staticmethod
    def _line_score(line: str, query_terms: list[str]) -> int:
        text = line.lower()
        if not query_terms:
            return len(text)
        return sum(text.count(term) for term in query_terms)

    @staticmethod
    def _preview(text: str, max_len: int = 280) -> str:
        clean = " ".join(text.split())
        return clean[:max_len] + ("..." if len(clean) > max_len else "")
