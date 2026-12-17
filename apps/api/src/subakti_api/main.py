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
from subakti_api.routers.master import router as master_router

app = FastAPI(
    title="Subakti API",
    version="0.2.0",
    description="Backend API Subakti — F01 Autentikasi/RBAC dan F02 Master Data Berversi + Audit.",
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
app.include_router(master_router)


@app.get("/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
