from __future__ import annotations

import re
from pathlib import Path

import frontmatter

from app.models.schemas import NoteModel

WIKILINK_PATTERN = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|[^\]]+)?\]\]")


class VaultLoader:
    def __init__(self, vault_path: str):
        self.vault_path = Path(vault_path)

    def load_notes(self) -> list[NoteModel]:
        if not self.vault_path.exists() or not self.vault_path.is_dir():
            raise FileNotFoundError(f"Vault path does not exist or is not a directory: {self.vault_path}")

        notes: list[NoteModel] = []
        for md_file in sorted(self.vault_path.rglob("*.md")):
            post = frontmatter.load(md_file)
            content = post.content.strip()
            metadata = dict(post.metadata)
            title = metadata.get("title") or md_file.stem
            links = self._extract_links(content)
            approval_status = str(metadata.get("approval_status", "approved")).strip().lower()
            access_level = str(metadata.get("access_level", "internal")).strip().lower()
            notes.append(
                NoteModel(
                    title=title,
                    path=str(md_file),
                    content=content,
                    metadata=metadata,
                    links=links,
                    approval_status=approval_status,
                    access_level=access_level,
                )
            )
        return notes

    @staticmethod
    def _extract_links(content: str) -> list[str]:
        found = WIKILINK_PATTERN.findall(content)
        deduped: list[str] = []
        seen: set[str] = set()
        for item in found:
            cleaned = item.strip()
            if cleaned and cleaned not in seen:
                deduped.append(cleaned)
                seen.add(cleaned)
        return deduped
