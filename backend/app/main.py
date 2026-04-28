from fastapi import FastAPI

from backend.app.api.routes import router as api_router
from backend.app.core.settings import settings
from backend.app.db.base import Base
from backend.app.db.session import async_engine


def create_app() -> FastAPI:
    app = FastAPI(title="InsightForge", version="0.1.0")
    app.include_router(api_router)

    @app.on_event("startup")
    async def _startup():
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    return app


app = create_app()


@app.get("/health")
async def health():
    return {"status": "ok", "env": settings.app_env}

