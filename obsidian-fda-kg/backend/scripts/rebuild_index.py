import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import settings
from app.services.qa_service import QAService


if __name__ == "__main__":
    service = QAService(
        vault_path=settings.obsidian_vault_path,
        top_k_retrieval=settings.top_k_retrieval,
        top_k_neighbors=settings.top_k_neighbors,
        public_only=settings.public_only,
    )
    print(
        {
            "notes": len(service.notes),
            "nodes": service.graph.number_of_nodes(),
            "edges": service.graph.number_of_edges(),
            "chunks": len(service.retriever.chunks),
            "semantic_index": service.retriever.semantic_available,
            "embedding_model": settings.embedding_model_name,
            "vector_index_path": settings.vector_index_path,
            "public_only": settings.public_only,
        }
    )
