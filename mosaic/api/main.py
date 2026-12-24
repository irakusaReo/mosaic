"""FastAPI app factory (06). Run: `uvicorn mosaic.api.main:app` (see `make api`).

Read-only: every endpoint serves committed releases, geo and artefacts. SYNTHETIC data only.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from mosaic.api.economic import router as economic_router
from mosaic.api.events import RuntimeAudit
from mosaic.api.repository import Repository
from mosaic.api.routes import router
from mosaic.api.schemas import Problem, meta
from mosaic.api.settings import Settings
from mosaic.config import get_config

TITLES = {
    400: "Bad request",
    403: "Forbidden",
    404: "Not found",
    405: "Method not allowed",
    413: "Request body too large",
    422: "Invalid request",
    429: "Too many requests",
    500: "Server error",
    503: "Service unavailable",
}


def problem(status: int, detail: str) -> JSONResponse:
    body = Problem(title=TITLES.get(status, "Error"), status=status, detail=detail, meta=meta())
    return JSONResponse(
        body.model_dump(), status_code=status, media_type="application/problem+json"
    )


class BodyCap:
    """Counts request body bytes as they arrive, so a chunked body (no Content-Length) is capped
    too (06: bodies <= 16 KB). The header check in `guard` answers early when a length is given."""

    def __init__(self, app: ASGIApp, limit: int) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # read the body first (at most limit + one chunk), then replay it to the app
        messages: list[Message] = []
        seen = 0
        while True:
            message = await receive()
            messages.append(message)
            if message["type"] != "http.request":
                break
            seen += len(message.get("body", b""))
            if seen > self.limit:
                await problem(413, f"Bodies are capped at {self.limit} bytes.")(
                    scope, receive, send
                )
                return
            if not message.get("more_body", False):
                break

        async def replay() -> Message:
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    cfg = get_config()
    app = FastAPI(
        title="Mosaic API (SYNTHETIC demo data)",
        version=settings.version,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.repo = Repository(settings)
    app.state.audit = RuntimeAudit(app.state.repo)

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return problem(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        detail = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()
        )
        return problem(422, detail)

    # Added first, so it sits inside the header middleware and sees each plain response with its
    # length; outside it, every response would arrive streamed and be compressed whatever its size.
    app.add_middleware(GZipMiddleware, minimum_size=cfg.api.gzip_min_bytes)

    app.add_middleware(BodyCap, limit=cfg.api.max_body_bytes)

    @app.middleware("http")
    async def guard(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        size = request.headers.get("content-length")
        if size is not None and size.isdigit() and int(size) > cfg.api.max_body_bytes:
            response: Response = problem(
                413, f"Bodies are capped at {cfg.api.max_body_bytes} bytes."
            )
        else:
            response = await call_next(request)
        response.headers["X-Mosaic-Synthetic"] = "true"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.allowed_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        expose_headers=["X-Mosaic-Synthetic", "X-Content-SHA256", "Content-Disposition"],
    )
    app.include_router(economic_router)  # first: /twin/economic before /twin/{county_code}
    app.include_router(router)
    return app


app = create_app()
