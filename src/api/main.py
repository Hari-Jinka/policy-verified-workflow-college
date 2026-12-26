from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.api.routes import router

load_dotenv(override=True)  # .env (never committed) wins over stray shell variables like LLM_PROVIDER=fake

app = FastAPI(title="Policy-Verified Workflow API", version="0.3.0")
app.include_router(router)


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    code = {401: "UNAUTHORIZED", 404: "NOT_FOUND", 409: "CONFLICT", 422: "VALIDATION_ERROR"}.get(exc.status_code, "ERROR")
    return JSONResponse(status_code=exc.status_code, content={"error": {"code": code, "message": str(exc.detail)}})


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    details = [{"field": ".".join(str(p) for p in e["loc"][1:]), "issue": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"error": {"code": "VALIDATION_ERROR",
                        "message": "invalid request", "details": details}})


def _llm_info():
    """Which model answers requests. Never includes the key."""
    import os
    provider = os.getenv("LLM_PROVIDER", "fake").lower()
    return {"provider": provider, "model": os.getenv("LLM_MODEL") or ("demo (always the same answer)" if provider == "fake" else "")}


@app.on_event("startup")
def announce_llm():
    info = _llm_info()
    print(f"[startup] LLM provider={info['provider']} model={info['model']}")


@app.get("/health")
def health():
    return {"status": "ok", "llm": _llm_info()}


@app.get("/")
def root():
    return {"name": "Policy-Verified Workflow API", "docs": "/docs", "health": "/health"}
