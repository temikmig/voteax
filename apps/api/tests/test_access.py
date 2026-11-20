from datetime import UTC, datetime, timedelta

import pytest
from fastapi import Request, Response
from pydantic import SecretStr

from app.access import Access, AccessUnavailable
from app.config import Settings


def build_request(*headers: tuple[bytes, bytes], scheme: str = "https") -> Request:
    return Request(
        {"type": "http", "scheme": scheme, "path": "/", "headers": list(headers)}
    )


def access() -> Access:
    return Access(
        Settings(
            session_secret=SecretStr("s" * 32),
            host_secret=SecretStr("h" * 32),
            ref_secret=SecretStr("r" * 32),
        )
    )


def test_session_renewal_preserves_identity_and_scopes_references() -> None:
    service = access()
    initial = Response()
    sid = service.set_session(build_request(), initial)
    cookie = initial.headers["set-cookie"]
    assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie
    assert "Max-Age=2592000" in cookie and "Path=/api/v1" in cookie
    request = build_request((b"cookie", cookie.split(";", 1)[0].encode()))
    assert service.session(request) == sid
    assert service.set_session(request, Response()) == sid
    assert service.voter_ref(sid, "AB") != service.voter_ref(sid, "CD")
    assert service.voter_ref(sid, "AB") != service.creator_ref(sid)


def test_host_link_and_cookie_have_distinct_scopes() -> None:
    service = access()
    expires = datetime.now(UTC) + timedelta(days=1)
    link = service.host_link("AB", expires)
    assert link.startswith("/host/AB#key=")
    key = link.split("=", 1)[1]
    assert service.valid_host_key("AB", key)
    assert not service.valid_host_key("CD", key)
    assert not service.has_host(
        build_request((b"cookie", f"voteax_host={key}".encode())), "AB"
    )

    response = Response()
    service.set_host(build_request(), response, "AB", expires)
    cookie = response.headers["set-cookie"]
    assert "Path=/api/v1/polls/AB/host" in cookie
    assert "HttpOnly" in cookie and "Secure" in cookie
    request = build_request((b"cookie", cookie.split(";", 1)[0].encode()))
    assert service.has_host(request, "AB")
    assert not service.has_host(request, "CD")

    past = datetime.now(UTC) - timedelta(seconds=1)
    expired_key = service.host_link("AB", past).split("=", 1)[1]
    assert not service.valid_host_key("AB", expired_key)


def test_origin_allowlist_and_missing_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("VERCEL_URL", "voteax-example.vercel.app")
    service = access()
    valid = (b"origin", b"https://voteax-example.vercel.app")
    assert service.allowed_origin(build_request(valid))
    assert not service.allowed_origin(build_request(valid, valid))
    assert not service.allowed_origin(
        build_request((b"origin", b"http://localhost:3000"))
    )
    with pytest.raises(AccessUnavailable):
        Access(Settings(session_secret=SecretStr(""))).set_session(
            build_request(), Response()
        )
