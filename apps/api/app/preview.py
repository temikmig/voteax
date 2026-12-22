from os import getenv
from typing import Annotated

from fastapi import APIRouter, Cookie, Request, Response

router = APIRouter(prefix="/api/v1/_preview", include_in_schema=False)
COOKIE_NAME = "voteax_preview_probe"
COOKIE_PATH = "/api/v1/_preview/cookie"


@router.get("/cookie")
def verify_cookie(
    request: Request,
    response: Response,
    probe: Annotated[str | None, Cookie(alias=COOKIE_NAME)] = None,
) -> dict[str, bool]:
    response.headers["Cache-Control"] = "no-store"
    response.set_cookie(
        COOKIE_NAME,
        "1",
        max_age=60,
        path=COOKIE_PATH,
        httponly=True,
        secure=getenv("VERCEL_ENV") == "preview" or request.url.scheme == "https",
        samesite="strict",
    )
    return {"received": probe == "1"}
