"""FastAPI application entry point.

Run locally:
    uvicorn app.main:app --reload

Docs: http://127.0.0.1:8000/docs  (Swagger UI, generated from response models)
"""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from .config import get_settings
from .database import init_db
from .errors import register_error_handlers
from .routers import companies, health

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown hooks (modern FastAPI replacement for on_event)."""
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "A small KYB (Know Your Business) data API demo: "
        "multi-source company resolution, field-level provenance, "
        "confidence scoring and batch enrichment for AI Agents."
    ),
    lifespan=lifespan,
)


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Attach a request id to every response for traceability."""
    request.state.request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


register_error_handlers(app)
app.include_router(health.router)
app.include_router(companies.router)
