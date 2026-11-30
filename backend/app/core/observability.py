"""Request IDs, one log line per request, and a safe answer when something unexpected breaks.

Every response carries `X-Request-ID` (the caller's, if it sent a sensible one), and every log line written while the request
runs carries the same id, so a report like "it failed, id 3f2a..." leads straight to the traceback."""

import contextvars
import logging
import re
import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse

request_id: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
log = logging.getLogger("careers")
_SAFE_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
_SECRET = re.compile(
    r"""(?i)\b(password|passwd|token|access_token|refresh_token|api_key|apikey|authorization|secret|code)(["']?\s*[=:]\s*["']?)(?:bearer\s+)?[^\s"',&}]+"""
)
SLOW_SECONDS = 2.0


def redact(message: str) -> str:
    return _SECRET.sub(r"\1\2***", message)


class _RequestContext(logging.Filter):
    """Adds the request id to the record and keeps secrets out of the message."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id.get()
        record.msg, record.args = redact(record.getMessage()), ()
        return True


def configure_logging() -> None:
    if any(getattr(h, "_careers", False) for h in log.handlers):
        return
    handler = logging.StreamHandler()
    handler._careers = True
    handler.addFilter(_RequestContext())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)


async def trace(request: Request, call_next):
    incoming = request.headers.get("x-request-id", "")
    rid = incoming if _SAFE_ID.fullmatch(incoming) else uuid.uuid4().hex
    token = request_id.set(rid)
    started = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error on %s %s", request.method, request.url.path)
            response = JSONResponse(
                {
                    "detail": "Something went wrong on our side. Quote the request id if you report it.",
                    "request_id": rid,
                },
                status_code=500,
            )
        took = time.perf_counter() - started
        # only what needs attention: errors and slow answers (uvicorn already logs every request)
        if response.status_code >= 500 or took >= SLOW_SECONDS:
            log.warning("%s %s -> %s in %.0f ms", request.method, request.url.path, response.status_code, took * 1000)
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        request_id.reset(token)
