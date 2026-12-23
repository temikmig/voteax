import argparse
import json
import os
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import (
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    Request,
    build_opener,
)


class Scripts(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.urls: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        source = dict(attrs).get("src")
        if tag == "script" and source and source.startswith("/_next/static/"):
            self.urls.append(source)


class RejectRedirects(HTTPRedirectHandler):
    max_redirections = 0


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check(origin: str, revision: str) -> None:
    parsed = urlsplit(origin)
    require(
        bool(parsed.hostname)
        and not (parsed.path or parsed.query or parsed.fragment)
        and parsed.username is None
        and (
            parsed.scheme == "https"
            or (
                parsed.scheme == "http"
                and parsed.hostname in ("127.0.0.1", "localhost")
            )
        ),
        "Укажите адрес HTTPS или локальный HTTP без пути, параметров и логина",
    )
    cookie_jar = CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookie_jar), RejectRedirects())
    headers = {"Cache-Control": "no-cache"}
    bypass = os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET")
    if bypass:
        require(
            parsed.scheme == "https"
            and bool(parsed.hostname and parsed.hostname.endswith(".vercel.app"))
            and origin == os.getenv("VERCEL_AUTOMATION_BYPASS_ORIGIN"),
            "Укажите точный адрес доверенного Preview для секрета защиты",
        )
        headers["x-vercel-protection-bypass"] = bypass

    def get(path: str) -> tuple[bytes, str]:
        with opener.open(Request(origin + path, headers=headers), timeout=15) as result:
            return result.read(), result.headers.get_content_type()

    for path in ("/", "/preview-check/voteax", "/preview-check/voteax"):
        page, content_type = get(path)
        markers = (
            ("Опросник VoteAX", "Из зала")
            if path == "/"
            else ("Проверка маршрута Preview",)
        )
        require(
            content_type == "text/html"
            and any(marker.encode() in page for marker in markers),
            "Неверная HTML-страница",
        )
    scripts = Scripts()
    scripts.feed(page.decode())
    require(bool(scripts.urls), "Next.js не вернул ссылку на статику")
    asset, content_type = get(scripts.urls[0])
    require(
        bool(asset) and "javascript" in content_type, "Статика Next.js не загрузилась"
    )

    for path in ("/api/v1/health/live", "/api/v1/health/ready"):
        body, content_type = get(path)
        require(
            content_type == "application/json"
            and json.loads(body) == {"status": "ok", "revision": revision},
            f"Неверный статус или ревизия для {path}",
        )

    cookie_path = "/api/v1/_preview/cookie"
    body, _ = get(cookie_path)
    require(
        json.loads(body) == {"received": False}, "Неверный ответ до получения cookie"
    )
    cookie = next(
        (entry for entry in cookie_jar if entry.name == "voteax_preview_probe"), None
    )
    require(cookie is not None, "Браузерный клиент не получил cookie")
    if cookie is not None:
        require(
            cookie.path == cookie_path and not cookie.domain_specified,
            "Слишком широкая cookie",
        )
        require(
            parsed.scheme != "https" or cookie.secure,
            "На HTTPS cookie должна быть Secure",
        )
    body, _ = get(cookie_path)
    require(
        json.loads(body) == {"received": True}, "Cookie не дошла обратно до FastAPI"
    )
    print("Проверены глубокая ссылка, статика Next.js, API, БД, ревизия и cookie.")


if __name__ == "__main__":
    arguments = argparse.ArgumentParser(
        description="Сквозная проверка Preview по одному адресу"
    )
    arguments.add_argument("origin")
    arguments.add_argument("revision")
    options = arguments.parse_args()
    try:
        check(options.origin.rstrip("/"), options.revision)
    except HTTPError as error:
        raise SystemExit(f"Проверка получила HTTP {error.code}") from error
    except (ValueError, URLError) as error:
        raise SystemExit(f"Проверка не прошла ({error})") from error
