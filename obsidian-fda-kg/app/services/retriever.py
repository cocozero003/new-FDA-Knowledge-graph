from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.models.schemas import Citation, NoteModel, SearchResult

TOKEN_PATTERN = re.compile(r"[\wก-๙]+", re.UNICODE)


class Retriever:
    def __init__(self, notes: list[NoteModel]):
        self.notes = notes
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            analyzer="char_wb",
            min_df=1,
        )
        self.documents = [self._combine_note_text(note) for note in notes]
        self.matrix = self.vectorizer.fit_transform(self.documents) if self.documents else None

    def _combine_note_text(self, note: NoteModel) -> str:
        metadata_text = " ".join(f"{k} {v}" for k, v in note.metadata.items())
        return f"{note.title}\n{metadata_text}\n{note.content}"

    def search(self, query: str, top_k: int = 5, include_drafts: bool = False, public_only: bool = False) -> list[SearchResult]:
        if not self.notes or self.matrix is None:
            return []

        query_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self.matrix).flatten()
        ranked_idx = np.argsort(scores)[::-1]

        results: list[SearchResult] = []
        for idx in ranked_idx:
            score = float(scores[idx])
            if score <= 0:
                continue
            note = self.notes[idx]
            if not include_drafts and note.approval_status != "approved":
                continue
            if public_only and note.access_level != "public":
                continue
            results.append(
                SearchResult(
                    title=note.title,
                    path=note.path,
                    score=round(score, 4),
                    preview=self._preview(note.content),
                    metadata=note.metadata,
                )
            )
            if len(results) >= top_k:
                break
        return results

    def build_citations(self, query: str, results: list[SearchResult], limit: int = 3) -> list[Citation]:
        query_terms = self._query_terms(query)
        citations: list[Citation] = []
        path_map = {Path(n.path).resolve(): n for n in self.notes}
        for item in results[:limit]:
            note = path_map.get(Path(item.path).resolve())
            if note is None:
                continue
            citations.append(self._best_citation(note, query_terms))
        return citations

    @staticmethod
    def _query_terms(query: str) -> list[str]:
        return [t.lower() for t in TOKEN_PATTERN.findall(query) if len(t.strip()) >= 2]

    def _best_citation(self, note: NoteModel, query_terms: list[str]) -> Citation:
        lines = note.content.splitlines() or [note.content]
        best_idx = 0
        best_score = -1
        for idx, line in enumerate(lines):
            score = self._line_score(line, query_terms)
            if score > best_score:
                best_score = score
                best_idx = idx

        start = max(0, best_idx - 1)
        end = min(len(lines) - 1, best_idx + 1)
        snippet = "\n".join(lines[start : end + 1]).strip()
        return Citation(
            title=note.title,
            path=note.path,
            line_start=start + 1,
            line_end=end + 1,
            snippet=snippet,
        )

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
