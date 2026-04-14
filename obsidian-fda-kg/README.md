# obsidian-fda-kg

A GitHub-ready Python project for building a lightweight knowledge graph and Q&A API from an Obsidian vault.

This upgraded version is designed for regulatory knowledge use cases such as Thai FDA service knowledge, FAQs, SOPs, legal references, submission pathways, and unit-level responsibilities.

## What it does

- Reads Markdown notes from an Obsidian vault
- Extracts wiki links like `[[Note Name]]`
- Parses YAML front matter as metadata
- Builds a directed knowledge graph
- Runs local semantic retrieval using TF-IDF
- Answers questions through a FastAPI API
- Returns supporting notes, graph neighbors, and line-based citations
- Hides draft notes from normal user search by default
- Supports simple approval workflow through admin endpoints

## Suitable use cases

- FAQ assistant for regulatory services
- Internal knowledge map for units, procedures, and legal basis
- Obsidian-first knowledge authoring with API access
- Prototype for future GraphRAG or Neo4j migration
- Controlled publishing workflow for draft and approved notes

## Project structure

```text
obsidian-fda-kg/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── models/
│   │   └── schemas.py
│   └── services/
│       ├── vault_loader.py
│       ├── graph_builder.py
│       ├── retriever.py
│       └── qa_service.py
├── sample_vault/
│   ├── OSSC.md
│   ├── Herbal Clinical Research.md
│   ├── Required Documents.md
│   └── FAQ Clinical Research.md
├── scripts/
│   └── rebuild_index.py
├── tests/
│   └── test_basic.py
├── requirements.txt
├── .gitignore
└── LICENSE
```

## Quick start

### 1. Create virtual environment

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Set vault path

Copy `.env.example` to `.env` and edit it if needed.

Windows PowerShell alternative:

```powershell
$env:OBSIDIAN_VAULT_PATH="sample_vault"
```

### 4. Run API

```bash
uvicorn app.main:app --reload
```

### 5. Open docs

- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`

## Metadata conventions for governance

Use front matter fields like this:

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

Normal search and question answering only use `approved` notes.

## Example API usage

### Ask a question

```bash
curl -X POST "http://127.0.0.1:8000/ask" \
  -H "Content-Type: application/json" \
  -d '{"question": "เอกสารที่ต้องใช้สำหรับการยื่นคำขอวิจัยสมุนไพรมีอะไรบ้าง"}'
```

### Search notes

```bash
curl "http://127.0.0.1:8000/search?q=clinical%20research"
```

### Show graph neighbors

```bash
curl "http://127.0.0.1:8000/graph/OSSC"
```

### List admin notes

```bash
curl "http://127.0.0.1:8000/admin/notes"
```

### Approve a draft note

```bash
curl -X POST "http://127.0.0.1:8000/admin/approve/FAQ%20Clinical%20Research" \
  -H "Content-Type: application/json" \
  -d '{"approval_status": "approved"}'
```

## Environment variables

| Variable | Description | Default |
|---|---|---|
| `OBSIDIAN_VAULT_PATH` | Path to Obsidian vault | `sample_vault` |
| `TOP_K_RETRIEVAL` | Number of notes to retrieve | `5` |
| `TOP_K_NEIGHBORS` | Number of graph neighbors to include | `10` |
| `PUBLIC_ONLY` | Return only `public` notes | `false` |

## How answering works

1. Load all notes and metadata
2. Build graph from wiki links
3. Create TF-IDF matrix from title, content, and metadata
4. Retrieve top relevant approved notes
5. Build a grounded answer from matched note excerpts
6. Return line-based citations for traceability
7. Include related graph neighbors as supporting context

This is intentionally transparent and auditable. It does not hallucinate a polished legal answer. It summarizes from the indexed notes.

## Limitations

- This is not a full legal reasoning engine
- Retrieval is local TF-IDF, not embeddings-based GraphRAG
- Admin endpoints do not include authentication in this starter repo
- Thai tokenization is still lightweight and can be further improved with embeddings or Thai NLP tokenization
- `restricted` notes are not yet protected with role-based permissions

## Recommended next upgrades

- Add sentence-transformer embeddings for better semantic search
- Add Neo4j backend for entity-level graph queries
- Add role-based access control
- Add audit trail for note changes
- Add LLM answer generation on top of retrieved notes
- Add reviewer and publisher roles for governance

## Running tests

```bash
pytest -q
```

## License

MIT
