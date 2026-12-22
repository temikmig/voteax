from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.access import Access
from app.config import Settings
from app.problems import Problem, problem_response

MAX_BODY_BYTES = 16_384


class MutationGuard:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or not scope["path"].startswith("/api/v1/")
        ):
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        headers = request.headers
        settings = Settings()
        if not Access(settings).allowed_origin(request):
            await problem_response(Problem(403, "invalid_origin"))(scope, receive, send)
            return
        if headers.get("x-poll-client") != "voteax-web":
            await problem_response(Problem(403, "invalid_client"))(scope, receive, send)
            return
        if (
            headers.get("content-type", "").split(";", 1)[0].strip().lower()
            != "application/json"
        ):
            await problem_response(Problem(415, "unsupported_media_type"))(
                scope, receive, send
            )
            return
        length = headers.get("content-length")
        if length is not None and (not length.isdecimal() or len(length) > 8):
            await problem_response(Problem(400, "invalid_content_length"))(
                scope, receive, send
            )
            return
        if length is not None and int(length) > MAX_BODY_BYTES:
            await problem_response(Problem(413, "body_too_large"))(scope, receive, send)
            return
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_BODY_BYTES:
                await problem_response(Problem(413, "body_too_large"))(
                    scope, receive, send
                )
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        consumed = False

        async def replay() -> Message:
            nonlocal consumed
            if consumed:
                return await receive()
            consumed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, replay, send)
