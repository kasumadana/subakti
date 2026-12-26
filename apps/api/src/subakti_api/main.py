from __future__ import annotations

from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from subakti_api.config import settings
from subakti_api.errors import (
    ApiError,
    api_error_handler,
    http_exception_handler,
    validation_error_handler,
)
from subakti_api.routers.auth import router as auth_router
from subakti_api.routers.corridors import router as corridors_router
from subakti_api.routers.drafts import router as drafts_router
from subakti_api.routers.master import router as master_router
from subakti_api.routers.public import router as public_router
from subakti_api.routers.runs import router as runs_router
from subakti_api.routers.sandbox import router as sandbox_router

app = FastAPI(
    title="Subakti API",
    version="0.4.0",
    description=(
        "Backend API Subakti — F01 Autentikasi/RBAC, F02 Master Data Berversi, "
        "F03 Snapshot & Adapter Cuaca Open-Meteo, F04–F08 Orkestrasi Agen/SSE/Persetujuan/"
        "Kesiapan/Publikasi Atomik, serta F12 Proyeksi Publik Anonim."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-Id"],
)


@app.middleware("http")
async def attach_correlation_id(request: Request, call_next) -> Response:
    correlation_id = request.headers.get("X-Request-Id") or f"req_{uuid4().hex[:16]}"
    request.state.correlation_id = correlation_id
    response: Response = await call_next(request)
    response.headers["X-Request-Id"] = correlation_id
    return response


app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(HTTPException, http_exception_handler)

app.include_router(auth_router)
app.include_router(corridors_router)
app.include_router(drafts_router)
app.include_router(master_router)
app.include_router(public_router)
app.include_router(runs_router)
app.include_router(sandbox_router)


@app.get("/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
