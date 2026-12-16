from fastapi import FastAPI

from subakti_api.config import settings

app = FastAPI(
    title="Subakti API",
    version="0.1.0",
    description="Backend API Subakti (kerangka D01/BE-02).",
)


@app.get("/healthz", tags=["system"])
def healthz() -> dict[str, str]:
    return {"status": "ok", "env": settings.app_env}
