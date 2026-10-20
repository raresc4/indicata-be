from app.main import app, create_app
from app.core.config import Settings, get_settings

__all__ = ["app", "create_app", "Settings", "get_settings", "main"]


def main() -> None:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
    )
