from __future__ import annotations

from dataclasses import dataclass

import httpx

from app.config import settings
from app.models.schemas import Citation, SearchResult


INSUFFICIENT_EVIDENCE_MESSAGE = "The knowledge base does not contain enough information to answer this question."


@dataclass(frozen=True)
class LLMContext:
    question: str
    results: list[SearchResult]
    citations: list[Citation]


class LLMProvider:
    def generate(self, context: LLMContext) -> str:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    def generate(self, context: LLMContext) -> str:
        if not context.citations:
            return INSUFFICIENT_EVIDENCE_MESSAGE
        lines = [f"Mock grounded answer for: {context.question}", ""]
        lines.append("Evidence summary:")
        for idx, citation in enumerate(context.citations, start=1):
            lines.append(f"- [{idx}] {citation.snippet}")
        lines.append("")
        lines.append("Citations:")
        for idx, citation in enumerate(context.citations, start=1):
            lines.append(f"[{idx}] {citation.title}, lines {citation.line_start}-{citation.line_end}")
        return "\n".join(lines)


class OpenAICompatibleProvider(LLMProvider):
    def generate(self, context: LLMContext) -> str:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not configured")
        payload = {
            "model": settings.openai_model,
            "messages": _messages(context),
            "temperature": 0,
        }
        headers = {"Authorization": f"Bearer {settings.openai_api_key}"}
        response = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=45,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"].strip()


class OllamaProvider(LLMProvider):
    def generate(self, context: LLMContext) -> str:
        payload = {
            "model": settings.ollama_model,
            "messages": _messages(context),
            "stream": False,
            "options": {"temperature": 0},
        }
        response = httpx.post(
            f"{settings.ollama_base_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        return data["message"]["content"].strip()


def get_llm_provider() -> LLMProvider:
    provider = settings.llm_provider.strip().lower()
    if provider == "openai":
        return OpenAICompatibleProvider()
    if provider == "ollama":
        return OllamaProvider()
    return MockLLMProvider()


def build_grounded_prompt(context: LLMContext) -> str:
    language_instruction = "Respond in Thai." if _contains_thai(context.question) else "Respond in English."
    evidence = []
    for idx, citation in enumerate(context.citations, start=1):
        evidence.append(
            f"[{idx}] title={citation.title}; lines={citation.line_start}-{citation.line_end}; "
            f"snippet={citation.snippet}"
        )

    evidence_text = "\n".join(evidence) if evidence else "NO EVIDENCE"
    return f"""You are answering questions for a regulatory knowledge system.

Rules:
- Answer only from the retrieved evidence below.
- If the evidence is insufficient, say: "{INSUFFICIENT_EVIDENCE_MESSAGE}"
- Always include citations using bracket numbers like [1].
- Do not invent laws, forms, timelines, fees, requirements, agencies, or FDA procedures.
- Do not rely on prior knowledge.
- {language_instruction}

Question:
{context.question}

Retrieved evidence:
{evidence_text}
"""


def _messages(context: LLMContext) -> list[dict[str, str]]:
    return [
        {
            "role": "system",
            "content": "You produce grounded, citation-bearing answers for a regulatory RAG system.",
        },
        {"role": "user", "content": build_grounded_prompt(context)},
    ]


def _contains_thai(text: str) -> bool:
    return any("\u0E00" <= char <= "\u0E7F" for char in text)
