from fastapi import FastAPI

app = FastAPI(title="Policy-Verified Workflow API", version="0.1.0")


@app.get("/health")
def health():
    return {"status": "ok"}
@app.get("/")
def root():
    return {"name": "Policy-Verified Workflow API", "docs": "/docs", "health": "/health"}