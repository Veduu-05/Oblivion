from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from sqlalchemy import text

from app.ai import index
from app.core import errors
from app.core.config import settings
from app.deps import Db
from app.routes import admin, auth, challenges, files, notifications, organizations, projects, proposals, reports, users


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    index.model()  # Search needs it, so a missing model stops the start instead of failing for visitors.
    yield


app = FastAPI(title="OBLIVION API", version="0.1.0", lifespan=lifespan,
              openapi_url=None if settings.production else "/openapi.json")
errors.install(app)

v1 = APIRouter(prefix="/api/v1")
for module in (auth, users, organizations, challenges, proposals, projects, files, notifications, reports, admin):
    v1.include_router(module.router)
app.include_router(v1)


@app.get("/api/v1/health")
def health(db: Db) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok"}
