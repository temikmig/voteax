from os import getenv

from fastapi import FastAPI

from app.health import router as health_router
from app.preview import router as preview_router


def create_app() -> FastAPI:
    application = FastAPI(
        title="Из зала", version="0.1.0", openapi_url="/api/v1/openapi.json"
    )
    application.include_router(health_router)
    probe_environment = getenv("VERCEL_ENV") in (None, "development", "preview")
    if probe_environment and getenv("VOTEAX_PREVIEW_PROBE") == "1":
        application.include_router(preview_router)
    return application


app = create_app()
