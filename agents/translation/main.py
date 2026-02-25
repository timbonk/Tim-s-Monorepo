import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from shared.utils.vault import Service, setup_service_secrets

setup_service_secrets(Service.AGENTS)

from translation.api import router  # noqa: E402
from translation.session_manager import session_manager  # noqa: E402


@asynccontextmanager
async def lifespan(app: FastAPI):
    await session_manager.start()
    yield
    await session_manager.stop()


is_local = os.environ.get("ENV") == "local"

app = FastAPI(
    title="Translation Service",
    description="Real-time bidirectional speech translation",
    version="0.1.0",
    docs_url="/docs" if is_local else None,
    redoc_url="/redoc" if is_local else None,
    openapi_url="/openapi.json" if is_local else None,
    lifespan=lifespan,
)

app.include_router(router)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "sessions": await session_manager.session_count(),
        "local_connections": session_manager.local_connection_count(),
        "instance_id": session_manager.instance_id,
    }
