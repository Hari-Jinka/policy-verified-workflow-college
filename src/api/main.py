import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv(override=True)  # .env (never committed) wins over stray shell variables like LLM_PROVIDER=fake

from src.api import admin_routes, auth_routes, flow_routes, lab_routes, routes  # noqa: E402
from src.storage import policies, users  # noqa: E402
from src.storage.database import database_label, get_engine  # noqa: E402


def _llm_info():
    """Which model answers requests. Never includes the key."""
    provider = os.getenv("LLM_PROVIDER", "fake").lower()
    return {"provider": provider, "model": os.getenv("LLM_MODEL") or ("demo (always the same answer)" if provider == "fake" else "")}


@asynccontextmanager
async def lifespan(app):
    get_engine()  # connects and creates/updates tables; fails loudly if the database is unreachable
    imported = policies.sync_from_yaml()
    boot = users.bootstrap_admin()
    info = _llm_info()
    print(f"[startup] database={database_label()}")
    print(f"[startup] LLM provider={info['provider']} model={info['model']}")
    if imported:
        print(f"[startup] imported rules for: {', '.join(imported)}")
    if boot:
        print(f"[startup] FIRST RUN: admin account created. username={boot[0]} password={boot[1]}  (change it, it is shown only once)")
    yield


app = FastAPI(title="Policy-Verified Workflow API", version="0.5.0", lifespan=lifespan)
for r in (auth_routes.router, routes.router, flow_routes.router, lab_routes.router, admin_routes.router):
    app.include_router(r)

# The React site may be served from another address than the API (for example Vite on :5173 or a deployed domain).
# CORS_ORIGINS is a comma-separated list; the default allows the local dev server only.
_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["*"], allow_headers=["*"])

CODES = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 409: "CONFLICT", 413: "TOO_LARGE",
         422: "VALIDATION_ERROR", 429: "TOO_MANY_ATTEMPTS"}


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code,
                        content={"error": {"code": CODES.get(exc.status_code, "ERROR"), "message": str(exc.detail)}})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "issue": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR",
                        "message": "invalid request", "details": details}})


@app.get("/health")
def health():
    return {"status": "ok", "llm": _llm_info(), "database": database_label().split(":")[0]}


@app.get("/")
def root():
    return {"name": "Policy-Verified Workflow API", "docs": "/docs", "health": "/health"}
