import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import settings

log = logging.getLogger("uvicorn.error")
CODES = {400: "bad_request", 401: "not_signed_in", 403: "forbidden", 404: "not_found", 405: "method_not_allowed",
         409: "conflict",
         413: "too_large", 415: "unsupported_type", 422: "invalid", 429: "too_many_requests"}


def reply(request: Request, status: int, message: str, details: object = None) -> JSONResponse:
    return JSONResponse({"error": {
        "code": CODES.get(status, "server_error"), "message": message,
        "details": details, "request_id": request.state.request_id,
    }}, status)


async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
    request.state.request_id = str(uuid4())
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin != settings.web_origin:
        # Second defence against cross-site requests, next to the SameSite cookie.
        response: Response = reply(request, 403, "Request came from another site.")
    else:
        try:
            response = await call_next(request)
        except Exception:
            log.exception("Unhandled error, request %s", request.state.request_id)
            response = reply(request, 500, "Something went wrong on our side.")
    response.headers["X-Request-ID"] = request.state.request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


async def http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101
    return reply(request, exc.status_code, str(exc.detail))


async def validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    # `input` is left out because it can hold a password.
    problems = [{"field": ".".join(map(str, e["loc"][1:])), "message": e["msg"]} for e in exc.errors()]
    text = "; ".join(f"{p['field']}: {p['message']}" for p in problems)
    return reply(request, 422, text, jsonable_encoder(problems))


def install(app: FastAPI) -> None:
    app.middleware("http")(guard)
    app.add_exception_handler(HTTPException, http_error)
    app.add_exception_handler(RequestValidationError, validation_error)
