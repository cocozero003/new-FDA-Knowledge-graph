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
            "public_only": settings.public_only,
        }
    )
