"""Standardized API error type and FastAPI exception handlers."""

from __future__ import annotations

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from subakti_api.schemas.common import ErrorDetail, ErrorEnvelope, ViolationItem


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        current_revision: int | None = None,
        violations: list[ViolationItem] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.current_revision = current_revision
        self.violations = violations or []


def get_correlation_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", "req_unknown")


def _build_error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    correlation_id: str,
    retryable: bool = False,
    current_revision: int | None = None,
    violations: list[ViolationItem] | None = None,
) -> JSONResponse:
    envelope = ErrorEnvelope(
        error=ErrorDetail(
            code=code,
            message=message,
            correlationId=correlation_id,
            retryable=retryable,
            currentRevision=current_revision,
            violations=violations or [],
        )
    )
    return JSONResponse(
        status_code=status_code,
        content=envelope.model_dump(by_alias=True),
        headers={"X-Request-Id": correlation_id},
    )


async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return _build_error_response(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        correlation_id=get_correlation_id(request),
        retryable=exc.retryable,
        current_revision=exc.current_revision,
        violations=exc.violations,
    )


async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    messages = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", []))
        msg = err.get("msg", "Invalid input")
        messages.append(f"{loc}: {msg}" if loc else msg)
    summary = "; ".join(messages) if messages else "Masukan tidak valid."
    return _build_error_response(
        status_code=422,
        code="VALIDATION_ERROR",
        message=summary,
        correlation_id=get_correlation_id(request),
        retryable=False,
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    code_map = {
        401: "UNAUTHENTICATED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        409: "CONFLICT",
    }
    code = code_map.get(exc.status_code, "HTTP_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else "Permintaan ditolak."
    return _build_error_response(
        status_code=exc.status_code,
        code=code,
        message=message,
        correlation_id=get_correlation_id(request),
        retryable=exc.status_code >= 500,
    )
