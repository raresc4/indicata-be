# server

A basic FastAPI project managed with [uv](https://docs.astral.sh/uv/), with
typed settings and secrets loaded from a `.env` file via `pydantic-settings`.

## Requirements

- [uv](https://docs.astral.sh/uv/) (Python package & project manager)
- Python 3.12+ (uv will fetch it automatically if needed)

## Setup

```bash
# Install dependencies into a local virtual environment
uv sync

# Create your local env file from the template and edit the secrets
cp .env.example .env
```

## Running

```bash
# Option 1: the project script (reads HOST/PORT/DEBUG from .env)
uv run server

# Option 2: FastAPI dev server with autoreload
uv run fastapi dev src/server/app.py

# Option 3: uvicorn directly
uv run uvicorn server.app:app --reload
```

The API is then available at http://127.0.0.1:8000 and interactive docs at
http://127.0.0.1:8000/docs.

## Endpoints

| Method | Path      | Description                                 |
| ------ | --------- | ------------------------------------------- |
| GET    | `/`       | Welcome message                             |
| GET    | `/health` | Health check + current environment          |
| GET    | `/config` | Non-sensitive config (secrets as booleans)  |

## Configuration & secrets

All settings live in `src/server/config.py` (`Settings`). Values are read from
environment variables and the `.env` file. The `.env` file is gitignored —
only `.env.example` is committed. Never put real secrets in `.env.example`.
