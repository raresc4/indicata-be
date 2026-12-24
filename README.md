# server

FastAPI backend for Indicata. It generates internal evaluation indicators from
the documents a user uploads to a project: PDFs are chunked, embedded and stored
in Postgres (pgvector), and each indicator is written by an LLM from the most
relevant chunks. See `AGENTS.md` for the architecture and conventions.

## Requirements

- [uv](https://docs.astral.sh/uv/) (Python 3.12+ is fetched automatically)
- Docker, for Postgres (with pgvector) and MinIO
- [Ollama](https://ollama.com) with the embedding model: `ollama pull bge-m3`
- For scanned PDFs: `sudo apt install tesseract-ocr tesseract-ocr-ron`
- For real generation: an opencode server reachable at `OPENCODE_BASE_URL`
  (set `LLM_USE_FAKE=false` and the `OPENCODE_*` and `LLM_*` values)

## Setup

```bash
uv sync
cp .env.example .env
docker compose up -d postgres minio
```

Add `DATABASE_URL` to `.env` (a `postgresql+asyncpg://` URL matching
`compose.yml`), then create the schema, load the universities and load the
doctorate indicator catalog:

```bash
uv run alembic upgrade head
uv run python -m app.core.seed_universities
uv run python -m app.core.seed_indicators
```

## Running

```bash
uv run server
# or
uv run uvicorn app.main:app --reload
```

The API is at http://127.0.0.1:8000 and interactive docs at
http://127.0.0.1:8000/docs.

## Tests

```bash
uv run pytest -q
```

Tests run against a separate `<database>_test` database that is created
automatically; Postgres must be running. Tests that need Ollama or Tesseract
skip themselves when those are not available.

## Main endpoints

| Method | Path                                                      | Description                                  |
| ------ | --------------------------------------------------------- | -------------------------------------------- |
| GET    | `/health`                                                 | Health check                                 |
| POST   | `/projects`                                               | Create a project and its indicators          |
| GET    | `/projects`                                               | List your projects with progress summaries   |
| GET    | `/projects/{project_id}`                                  | One project's summary                        |
| DELETE | `/projects/{project_id}`                                  | Delete a project with all its data           |
| POST   | `/projects/{project_id}/documents`                        | Upload a PDF (processed in the background)   |
| GET    | `/projects/{project_id}/documents`                        | List documents with status and chunk count   |
| GET    | `/projects/{project_id}/documents/{document_id}`          | Document status                              |
| DELETE | `/projects/{project_id}/documents/{document_id}`          | Delete a document and its chunks             |
| GET    | `/projects/{project_id}/indicators`                       | List the project's indicators                |
| POST   | `/projects/{project_id}/indicators/{indicator_id}/generate` | Generate a new version from the documents  |

Generation returns 409 until the project has at least one document with status
`processed`.

## Configuration

Settings are read from environment variables and `.env` through
`app/core/config.py`. `.env` is gitignored; only `.env.example` is committed.
Never put real secrets in `.env.example`.
