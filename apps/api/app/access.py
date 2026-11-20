"""Access tokens and opaque references for polls."""

from datetime import UTC, datetime
from hashlib import sha256
from hmac import digest
from os import getenv
from secrets import token_urlsafe
from urllib.parse import quote

from fastapi import Request, Response
from itsdangerous import BadData, URLSafeTimedSerializer
from pydantic import SecretStr

from app.config import Settings

SESSION_COOKIE = "voteax_session"
HOST_COOKIE = "voteax_host"
SESSION_AGE = 30 * 24 * 60 * 60
SESSION_PATH = "/api/v1"


class AccessUnavailable(Exception):
    """The access layer has no configured key."""


def _secret(secret: SecretStr | None) -> str:
    value = secret.get_secret_value() if secret is not None else ""
    if len(value.encode()) < 32:
        raise AccessUnavailable()
    return value


def _secure(request: Request) -> bool:
    return request.scope.get("scheme") == "https" or bool(getenv("VERCEL_ENV"))


def _host_path(code: str) -> str:
    return f"/api/v1/polls/{quote(code, safe='')}/host"


class Access:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _signer(self, purpose: str) -> URLSafeTimedSerializer:
        secret = (
            self.settings.session_secret
            if purpose == "session"
            else self.settings.host_secret
        )
        return URLSafeTimedSerializer(
            _secret(secret),
            salt=f"voteax-v1:{purpose}",
            signer_kwargs={"digest_method": sha256},
        )

    def session(self, request: Request) -> str | None:
        token = request.cookies.get(SESSION_COOKIE)
        if not token:
            return None
        try:
            sid = self._signer("session").loads(token, max_age=SESSION_AGE)
        except BadData:
            return None
        return sid if isinstance(sid, str) else None

    def set_session(
        self, request: Request, response: Response, session: str | None = None
    ) -> str:
        identifier = session or self.session(request) or token_urlsafe(32)
        response.set_cookie(
            SESSION_COOKIE,
            self._signer("session").dumps(identifier),
            max_age=SESSION_AGE,
            path=SESSION_PATH,
            secure=_secure(request),
            httponly=True,
            samesite="lax",
        )
        return identifier

    def _reference(self, value: str) -> str:
        secret = _secret(self.settings.ref_secret).encode()
        return digest(secret, value.encode(), "sha256").hex()

    def creator_ref(self, session: str) -> str:
        return self._reference(f"creator:{session}")

    def voter_ref(self, session: str, code: str) -> str:
        return self._reference(f"voter:{code}:{session}")

    def subject_ref(self, subject: str) -> str:
        return self._reference(f"limit:{subject}")

    def ensure_host_configured(self) -> None:
        _secret(self.settings.host_secret)

    def host_link(self, code: str, expires_at: datetime) -> str:
        token = self._signer("host-link").dumps([code, int(expires_at.timestamp())])
        return f"/host/{quote(code, safe='')}#key={quote(token, safe='')}"

    def _valid_host_token(self, purpose: str, code: str, token: str) -> bool:
        try:
            claims = self._signer(purpose).loads(token)
        except BadData:
            return False
        return (
            isinstance(claims, list)
            and len(claims) == 2
            and claims[0] == code
            and type(claims[1]) is int
            and claims[1] > datetime.now(UTC).timestamp()
        )

    def valid_host_key(self, code: str, key: str) -> bool:
        return self._valid_host_token("host-link", code, key)

    def has_host(self, request: Request, code: str) -> bool:
        token = request.cookies.get(HOST_COOKIE)
        return bool(token and self._valid_host_token("host-cookie", code, token))

    def set_host(
        self, request: Request, response: Response, code: str, expires_at: datetime
    ) -> None:
        token = self._signer("host-cookie").dumps([code, int(expires_at.timestamp())])
        ttl = max(0, int((expires_at - datetime.now(UTC)).total_seconds()))
        response.set_cookie(
            HOST_COOKIE,
            token,
            max_age=ttl,
            path=_host_path(code),
            secure=_secure(request),
            httponly=True,
            samesite="lax",
        )

    def allowed_origin(self, request: Request) -> bool:
        origins = {
            value.strip()
            for value in self.settings.allowed_origins.split(",")
            if value.strip()
        }
        if getenv("VERCEL_ENV"):
            for name in (
                "VERCEL_URL",
                "VERCEL_BRANCH_URL",
                "VERCEL_PROJECT_PRODUCTION_URL",
            ):
                if hostname := getenv(name):
                    origins.add(f"https://{hostname}")
        elif not origins:
            origins.update(("http://127.0.0.1:3000", "http://localhost:3000"))
        requested = request.headers.getlist("origin")
        return len(requested) == 1 and requested[0] in origins
