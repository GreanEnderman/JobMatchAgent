from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import SettingsError, get_settings
from app.core.logging import configure_logging
from app.dev.router import router as dev_router
from app.dev.seed import seed_dev_data
from app.match.router import router as match_router
from app.recommendations.router import router as recommendations_router
from app.students.router import router as student_router


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings = get_settings()
    if settings.app_env == "local":
        seed_dev_data()
    yield


app = FastAPI(title="JobMatchAgent API", lifespan=lifespan)
app.include_router(dev_router)
app.include_router(student_router)
app.include_router(recommendations_router)
app.include_router(match_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "jobmatch-backend"}


@app.get("/config/status")
def config_status() -> dict[str, object]:
    settings = get_settings()
    return {
        "app_env": settings.app_env,
        "reserved": {
            "database_url": bool(settings.database_url),
        },
    }


__all__ = ["SettingsError", "app"]
