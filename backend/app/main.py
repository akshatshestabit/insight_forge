from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.routes import router as api_router
from backend.app.core.settings import settings
from backend.app.db.base import Base
from backend.app.db.session import async_engine


def create_app() -> FastAPI:
    app = FastAPI(title="InsightForge", version="0.1.0")
    origins = [o.strip() for o in settings.cors_allow_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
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

