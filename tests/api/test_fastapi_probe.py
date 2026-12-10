"""Probe of the exact FastAPI 0.166 / Starlette 1.10 calls mosaic.api relies on (rule 3)."""

from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException


def _app(tmp: Path) -> FastAPI:
    app = FastAPI(openapi_url="/api/v1/openapi.json", docs_url="/api/v1/docs")
    app.add_middleware(
        CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["GET", "POST"]
    )

    @app.middleware("http")
    async def header(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Probe"] = "true"
        return response

    @app.exception_handler(StarletteHTTPException)
    async def http_problem(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(
            {"title": "x", "status": exc.status_code},
            status_code=exc.status_code,
            media_type="application/problem+json",
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse({"status": 422}, 422, media_type="application/problem+json")

    router = APIRouter(prefix="/api/v1")

    @router.get("/items")
    def items(start: Annotated[str | None, Query(alias="from")] = None) -> dict[str, str | None]:
        return {"from": start}

    @router.get("/missing")
    def missing() -> None:
        raise HTTPException(404, "nope")

    @router.get("/file")
    def file() -> FileResponse:
        return FileResponse(tmp / "a.csv", filename="a.csv", media_type="text/csv")

    app.include_router(router)
    return app


def test_probe(tmp_path: Path) -> None:
    (tmp_path / "a.csv").write_text("x\n1\n")
    c = TestClient(_app(tmp_path))
    r = c.get("/api/v1/items", params={"from": "2025-01-06"})
    assert r.json() == {"from": "2025-01-06"} and r.headers["X-Probe"] == "true"
    r = c.get("/api/v1/missing")
    assert r.status_code == 404 and r.headers["content-type"] == "application/problem+json"
    assert r.headers["X-Probe"] == "true"
    assert c.get("/api/v1/nowhere").headers["content-type"] == "application/problem+json"
    assert c.get("/api/v1/items", params={"from": ["a", "b"]}).status_code == 200
    r = c.get("/api/v1/file")
    assert r.text == "x\n1\n" and 'filename="a.csv"' in r.headers["content-disposition"]
    r = c.options(
        "/api/v1/items",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    spec = c.get("/api/v1/openapi.json").json()
    assert spec["paths"]["/api/v1/items"]["get"]["parameters"][0]["name"] == "from"
