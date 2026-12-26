from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, get_settings
from app.core.error_handlers import register_exception_handlers
from app.auth.router import router as auth_router
from app.core.storage import ensure_documents_bucket, ensure_templates_bucket
from app.core.db import async_session
from app.document.ingestion import fail_interrupted_documents
from app.document.router import router as document_router
from app.indicator.router import router as indicator_router
from app.job.router import router as job_router
from app.job.service import fail_interrupted_jobs
from app.project.router import router as project_router

SettingsDep = Annotated[Settings, Depends(get_settings)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    await ensure_templates_bucket()
    await ensure_documents_bucket()
    await fail_interrupted_documents(async_session)
    await fail_interrupted_jobs(async_session)
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:4200"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(auth_router)
    app.include_router(project_router)
    app.include_router(job_router)
    app.include_router(indicator_router)
    app.include_router(document_router)

    @app.get("/")
    def read_root() -> dict[str, str]:
        return {"message": f"Welcome to {settings.app_name}"}

    @app.get("/health")
    def health(config: SettingsDep) -> dict[str, str]:
        return {"status": "ok", "environment": config.environment}

    @app.get("/config")
    def show_config(config: SettingsDep) -> dict[str, object]:
        return {
            "app_name": config.app_name,
            "environment": config.environment,
            "debug": config.debug,
            "secret_key_configured": config.secret_key != "change-me",
            "api_key_configured": bool(config.api_key),
        }

    return app


app = create_app()
