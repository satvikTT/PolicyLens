"""Local HTTP API and self-contained browser client."""

import json
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from src.corpus import BASE
from src.service import Workspace, exercise

Role = Literal["public", "internal", "restricted"]


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=450)
    k: int = Field(default=5, ge=1, le=10)
    method: Literal["BM25", "TF-IDF", "LSA", "Hybrid"] = "BM25"
    source: str | None = Field(default=None, max_length=60)
    role: Role = "public"


def create(demo=False, directory=None):
    if directory is None:
        directory = BASE / (".demo_runtime" if demo else ".runtime")

    @asynccontextmanager
    async def lifespan(app):
        app.state.ws = Workspace(demo, directory)
        yield

    api = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    api.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )
    api.mount("/static", StaticFiles(directory=BASE / "app" / "static"), name="static")

    @api.middleware("http")
    async def guard(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin != "http://" + request.headers.get("host", ""):
            return JSONResponse({"detail": "Local requests only"}, 403)
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdigit() or int(size) > 8192:
                return JSONResponse({"detail": "Invalid request size"}, 413)
            if (
                request.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                return JSONResponse({"detail": "Expected JSON"}, 415)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'",
            }
        )
        return response

    @api.exception_handler(PermissionError)
    async def unavailable(request, error):
        return JSONResponse({"detail": "This source or role is unavailable."}, 403)

    @api.exception_handler(RuntimeError)
    async def stopped(request, error):
        return JSONResponse(
            {
                "detail": "Operation stopped. Check local audit integrity and disk access."
            },
            503,
        )

    @api.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return JSONResponse({"detail": "Check the search text and filters."}, 422)

    @api.get("/")
    def home():
        return FileResponse(BASE / "app" / "index.html")

    @api.get("/api/info")
    def info(role: Role = "public"):
        return api.state.ws.metadata(role)

    @api.post("/api/search")
    def search(q: Query):
        return api.state.ws.search(**q.model_dump())

    @api.get("/api/page/{doc}/{page}")
    def page(doc: str, page: int, role: Role = "public"):
        return api.state.ws.page(role, doc, page)

    @api.get("/api/benchmark")
    def benchmark():
        return json.loads(
            (BASE / "experiments" / "summary.json").read_text(encoding="utf8")
        )

    @api.get("/api/results.csv")
    def csv():
        return FileResponse(
            BASE / "experiments" / "results.csv", filename="policylens-results.csv"
        )

    @api.post("/api/checks")
    def checks():
        return dict(checks=exercise(), audit=api.state.ws.audit.verify())

    return api
