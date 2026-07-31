import json
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.security import decode_token

logger = logging.getLogger("access")


class RequestLogMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        request_id = uuid.uuid4().hex[:12]
        request.state.request_id = request_id

        start = time.perf_counter()
        response = await call_next(request)
        duration = time.perf_counter() - start

        user_id = getattr(request.state, "user_id", None)
        if user_id is None:
            try:
                auth = request.headers.get("Authorization", "")
                if auth.startswith("Bearer "):
                    payload = decode_token(auth.split(" ", 1)[1])
                    user_id = payload.get("sub") if payload else None
            except Exception:
                pass

        extra = {
            "req_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": round(duration * 1000, 1),
            "duration": f"{duration:.1f}s",
            "user": user_id,
            "ip": request.client.host if request.client else None,
        }

        if response.status_code >= 500:
            logger.error("", extra=extra)
        elif response.status_code >= 400:
            logger.warning("", extra=extra)
        else:
            logger.info("", extra=extra)

        response.headers["X-Request-ID"] = request_id
        return response


class StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        base = {
            "ts": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in ("req_id", "method", "path", "status", "duration", "user"):
            val = getattr(record, key, None)
            if val is not None:
                base[key] = val
        return json.dumps(base, ensure_ascii=False, default=str)


def setup_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter(datefmt="%Y-%m-%dT%H:%M:%S"))
    logging.getLogger("access").addHandler(handler)
    logging.getLogger("access").setLevel(logging.INFO)

    root = logging.getLogger()
    for h in root.handlers:
        root.removeHandler(h)
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    logging.getLogger("passlib").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("crawl4ai").setLevel(logging.WARNING)
    logging.getLogger("sentence_transformers").setLevel(logging.WARNING)
