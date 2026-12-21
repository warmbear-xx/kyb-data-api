"""Centralised error contract.

Every error returns the same JSON shape:
    {"code": "NOT_FOUND", "message": "...", "request_id": "..."}

Stable machine-readable codes matter for API consumers (including Agents):
they can branch on `code` instead of parsing human-readable messages.
"""
from __future__ import annotations

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: list | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []
        super().__init__(message)


class NotFoundError(ApiError):
    def __init__(self, message: str = "Company not found") -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, "NOT_FOUND", message)


class UnauthorizedError(ApiError):
    def __init__(self, message: str = "Invalid or missing API key") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, "UNAUTHORIZED", message)


class RateLimitError(ApiError):
    def __init__(self, message: str = "Rate limit exceeded") -> None:
        super().__init__(status.HTTP_429_TOO_MANY_REQUESTS, "RATE_LIMITED", message)


def _payload(code: str, message: str, request_id: str, details: list | None = None) -> dict:
    body = {"code": code, "message": message, "request_id": request_id}
    if details:
        body["details"] = details
    return body


def register_error_handlers(app) -> None:
    @app.exception_handler(ApiError)
    async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(
                exc.code, exc.message, getattr(request.state, "request_id", ""), exc.details
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {"field": ".".join(str(p) for p in err["loc"][1:]), "msg": err["msg"]}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_payload(
                "VALIDATION_ERROR",
                "Request parameters are invalid",
                getattr(request.state, "request_id", ""),
                details,
            ),
        )
