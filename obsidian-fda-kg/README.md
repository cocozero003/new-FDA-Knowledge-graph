# obsidian-fda-kg

Production-oriented full-stack starter for building a lightweight FDA knowledge graph and Q&A API from an Obsidian Markdown vault.

The backend is a FastAPI service that loads Markdown notes, parses YAML front matter, builds a directed note graph, performs hybrid retrieval with citation-level answers, and exposes authenticated knowledge-management workflows for office use.

## Project Structure

```text
obsidian-fda-kg/
|-- backend/
|   |-- app/
|   |-- tests/
|   |-- scripts/
|   |-- requirements.txt
|   |-- .env.example
|   `-- Dockerfile
|-- frontend/
|   `-- Dockerfile
|-- docker/
|-- sample_vault/
|-- docs/
|-- docker-compose.yml
|-- docker-compose.dev.yml
|-- .env.example
|-- README.md
`-- LICENSE
```

## Backend Local Development

Create and activate a virtual environment from the project root:

```bash
cd obsidian-fda-kg/backend
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Install optional semantic retrieval dependencies:

```bash
pip install -r requirements-embeddings.txt
```

Optionally configure environment variables:

```bash
cp .env.example .env
```

Set a strong `JWT_SECRET_KEY` before using the API outside local development.

Run the API:

```bash
uvicorn app.main:app --reload
```

Open:

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

Run tests:

```bash
pytest -q
```

Create the first admin user:

```bash
python scripts/seed_admin.py --email admin@example.com
```

For non-interactive local setup only, you can pass `--password`.

## Frontend Local Development

In a second terminal from the project root:

```bash
cd obsidian-fda-kg/frontend
npm install
npm run dev
```

The frontend reads `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8000`. Copy `frontend/.env.example` to `frontend/.env` if you need to point at a different backend.

Open the app at `http://127.0.0.1:5173`.

## Docker Compose Deployment

From the project root:

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`

The default stack starts three services:

- `database`: Postgres with a persistent `postgres_data` volume.
- `backend`: FastAPI on port `8000`, backed by Postgres.
- `frontend`: nginx serving the Vite production build on port `3000`.

No separate vector database service is required for the current implementation; the local vector index is persisted in a Docker volume.

Persistent data is stored in named Docker volumes:

- `postgres_data`: users and audit log records.
- `vault_data`: uploaded and edited Markdown notes.
- `vector_index_data`: local retrieval/vector index files.

The backend image seeds `vault_data` from `sample_vault/` on the first run. Later uploads and edits stay in the volume across container restarts.

Create the first admin after the backend is healthy:

```bash
docker compose exec backend python scripts/seed_admin.py --email admin@example.com
```

For hot-reload development with the same database service:

```bash
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `OBSIDIAN_VAULT_PATH` | Path to the Markdown vault | `<project-root>/sample_vault` |
| `EMBEDDING_MODEL_NAME` | Sentence Transformers model for semantic retrieval | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` |
| `VECTOR_INDEX_PATH` | Local FAISS index directory | `<project-root>/backend/.vector_index` |
| `CHUNK_SIZE_LINES` | Markdown chunk size for retrieval | `24` |
| `CHUNK_OVERLAP_LINES` | Overlap between Markdown chunks | `4` |
| `TOP_K_RETRIEVAL` | Number of notes to retrieve | `5` |
| `TOP_K_NEIGHBORS` | Number of graph neighbors to return | `10` |
| `PUBLIC_ONLY` | Return only notes with `access_level: public` | `false` |

For local development from `backend/`, use `OBSIDIAN_VAULT_PATH=../sample_vault`.

## Main Endpoints

- `POST /auth/register`
- `POST /auth/login`
- `GET /auth/me`
- `GET /health`
- `POST /ask`
- `GET /search?q=...`
- `GET /notes`
- `GET /notes/{note_id}`
- `POST /notes/upload`
- `PATCH /notes/{note_title}/metadata`
- `GET /dashboard`
- `GET /graph`
- `GET /graph/{note_title}`
- `GET /admin/notes`
- `POST /admin/notes/{note_title}/approve`
- `POST /admin/notes/{note_title}/archive`
- `POST /admin/rebuild-index`
- `GET /admin/audit-log`

Admin publishing endpoints require an `admin` JWT. Reviewer accounts can view draft/restricted notes but cannot approve, archive, or rebuild the index.

## Knowledge Management Features

- Dashboard metrics show approved, draft, and archived notes, plus owner-unit and access-level breakdowns.
- Note detail pages render Markdown content, metadata, outgoing wiki links, and incoming backlinks.
- Admins and reviewers can upload `.md` files with YAML front matter. Reviewer uploads are always saved as drafts.
- Admins can edit `approval_status`, `access_level`, `owner_unit`, and `type` from the UI.
- Admin actions such as upload, metadata edit, approve, archive, and rebuild index are recorded in the audit log.

## Governance Metadata

Notes can use YAML front matter such as:

```markdown
---
type: faq
owner_unit: OSSC
approval_status: approved
access_level: internal
---
```

Recommended values:

- `approval_status`: `draft`, `approved`, `archived`
- `access_level`: `public`, `internal`, `restricted`

Normal search and question answering hide draft notes unless `include_drafts=true` is supplied.

## Notes

- The frontend directory contains the React/Vite client.
- Admin endpoints require an `admin` JWT.
- Retrieval is hybrid when `sentence-transformers` and FAISS are available: 50% semantic similarity, 30% TF-IDF keyword score, and 20% graph-neighbor boost. If the embedding model or FAISS cannot load, the API falls back to the TF-IDF retriever.
