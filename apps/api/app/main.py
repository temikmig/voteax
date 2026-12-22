from os import getenv

from fastapi import FastAPI

from app.health import router as health_router
from app.http.guard import MutationGuard
from app.http.routes import router as polls_router
from app.preview import router as preview_router
from app.problems import FieldIssue, ProblemBody, install_problem_handlers
from app.telemetry import RequestTelemetry


class PollApplication(FastAPI):
    def openapi(self) -> dict[str, object]:
        schema = super().openapi()
        models = schema.setdefault("components", {}).setdefault("schemas", {})
        problem = ProblemBody.model_json_schema(
            ref_template="#/components/schemas/{model}"
        )
        problem.pop("$defs", None)
        models["FieldIssue"] = FieldIssue.model_json_schema()
        models["ProblemBody"] = problem
        return schema


def create_app() -> FastAPI:
    application = PollApplication(
        title="Из зала", version="0.1.0", openapi_url="/api/v1/openapi.json"
    )
    application.add_middleware(MutationGuard)
    application.add_middleware(RequestTelemetry)
    install_problem_handlers(application)
    application.include_router(health_router)
    application.include_router(polls_router)
    probe_environment = getenv("VERCEL_ENV") in (None, "development", "preview")
    if probe_environment and getenv("VOTEAX_PREVIEW_PROBE") == "1":
        application.include_router(preview_router)
    return application


app = create_app()
