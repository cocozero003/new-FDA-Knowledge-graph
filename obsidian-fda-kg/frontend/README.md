# Thai FDA Knowledge Graph Frontend

React + Vite + TypeScript frontend for the FastAPI knowledge graph backend.

## Local Development

```bash
npm install
npm run dev
```

The app reads `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8000`.

```bash
cp .env.example .env
```

Run the backend from `../backend`:

```bash
uvicorn app.main:app --reload
```

Seed an admin account before using admin publishing controls:

```bash
cd ../backend
python scripts/seed_admin.py --email admin@example.com
```

Open the frontend at `http://127.0.0.1:5173`.

## Office Knowledge Features

- Dashboard metrics for note status, owner units, access levels, and latest updates.
- Markdown note detail pages with metadata, outgoing wiki links, and incoming backlinks.
- Admin/reviewer Markdown upload flow.
- Admin metadata editing and note approval controls.
- Admin/reviewer audit log view.
