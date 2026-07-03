# Development Notes

## Backend

Run backend commands from `backend/`:

```bash
pip install -r requirements.txt
pytest -q
uvicorn app.main:app --reload
```

The default application settings resolve the bundled vault at `../sample_vault` when running locally.

Rebuild the retrieval index:

```bash
python scripts/rebuild_index.py
```

When `sentence-transformers` and FAISS are installed, rebuild creates a persistent local vector index at `VECTOR_INDEX_PATH`. If those dependencies or the configured model are unavailable, search continues with TF-IDF fallback.

Install semantic retrieval dependencies with:

```bash
pip install -r requirements-embeddings.txt
```

## Docker

Run from the repository root:

```bash
docker compose up --build
```
