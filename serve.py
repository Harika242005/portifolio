"""Serve the portfolio and record visitor names in a local SQLite database."""

import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
from html import escape
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from secrets import token_bytes, token_urlsafe
import sqlite3
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT = Path(__file__).resolve().parent
SESSION_DURATION = timedelta(hours=24)
COOKIE_NAME = "harika_portfolio_entry"
ASSETS = {
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/portfolio.js": ("portfolio.js", "text/javascript; charset=utf-8"),
    "/contact.js": ("contact.js", "text/javascript; charset=utf-8"),
    "/Graduation.png": ("Graduation.png", "image/png"),
    "/WhatsApp%20Image%202025-12-12%20at%2022.56.16.jpeg": (
        "WhatsApp Image 2025-12-12 at 22.56.16.jpeg", "image/jpeg"
    ),
    "/s2.pdf": ("s2.pdf", "application/pdf"),
}


def database(path):
    return closing(sqlite3.connect(path, timeout=10))


def initialize_database(path):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with database(path) as connection, connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS visitors (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                visited_at TEXT NOT NULL,
                session_hash TEXT NOT NULL UNIQUE,
                session_expires TEXT NOT NULL
            )
        """)
    path.chmod(0o600)


def start_page(ask_name=False, error="", name=""):
    if ask_name:
        title = "What’s your name?"
        error_message = f'<p class="entry-error" role="alert">{escape(error)}</p>' if error else ""
        content = f'''
            <p class="entry-description" id="name-notice">Harika will save your name in her visitor log.</p>
            <form class="entry-form" method="post" action="/start">
                <label for="visitor-name">Your name</label>
                <input class="form-input" id="visitor-name" name="name"
                       autocomplete="name" maxlength="120" required
                       aria-describedby="name-notice" value="{escape(name, quote=True)}">
                {error_message}
                <button class="button button-primary" type="submit">Open portfolio <span aria-hidden="true">↗</span></button>
            </form>
            <a class="entry-back" href="/">Back</a>
        '''
    else:
        title = "Harika’s portfolio"
        content = '''
            <p class="entry-description">Projects and experience in AI and web development.</p>
            <a class="button button-primary" href="/start">Open to see Harika’s portfolio <span aria-hidden="true">↗</span></a>
        '''
    return f'''<!doctype html>
<html lang="en" data-theme="dark">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{escape(title)}</title>
    <link rel="stylesheet" href="/style.css">
</head>
<body class="entry-page">
    <main class="entry-panel">
        <a class="logo entry-logo" href="/">Harika<span>.</span></a>
        <h1>{escape(title)}</h1>
        {content}
    </main>
</body>
</html>'''.encode("utf-8")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def record_hosted_visit(url, name):
    request = Request(url, data=urlencode({"name": name}).encode("utf-8"))
    try:
        response = build_opener(NoRedirect).open(request, timeout=10)
    except HTTPError as error:
        # The existing visitor service acknowledges a stored name with a redirect.
        if error.code != 303:
            error.close()
            raise
        response = error
    with response:
        return response.status == 303 and response.headers.get("Location") == "/portfolio"


def new_hosted_session(key):
    expires = int(datetime.now(timezone.utc).timestamp() + SESSION_DURATION.total_seconds())
    payload = f"{expires}.{token_urlsafe(24)}"
    signature = hmac.digest(key, payload.encode("ascii"), "sha256").hex()
    return f"{payload}.{signature}"


def valid_hosted_session(key, token):
    try:
        expires, nonce, signature = token.split(".")
        if len(expires) != 10 or len(nonce) != 32 or len(signature) != 64:
            return False
        if int(expires) <= datetime.now(timezone.utc).timestamp():
            return False
        expected = hmac.digest(key, f"{expires}.{nonce}".encode("ascii"), "sha256").hex()
        return hmac.compare_digest(signature, expected)
    except (ValueError, UnicodeError):
        return False


class PortfolioHandler(BaseHTTPRequestHandler):
    def send_content(self, status, data, media_type, *, private=True):
        self.send_response(status)
        self.send_header("Content-Type", media_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        if private:
            self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_page(self, data, status=HTTPStatus.OK):
        self.send_content(status, data, "text/html; charset=utf-8")

    def redirect(self, path, cookie=None):
        self.send_response(HTTPStatus.SEE_OTHER)
        self.send_header("Location", path)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()

    def has_entry(self):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except CookieError:
            return False
        token = cookies.get(COOKIE_NAME)
        if not token:
            return False
        if self.server.visitor_log_url:
            return valid_hosted_session(self.server.session_key, token.value)
        if len(token.value) != 43:
            return False
        digest = sha256(token.value.encode()).hexdigest()
        now = datetime.now(timezone.utc).isoformat()
        with database(self.server.db_path) as connection:
            row = connection.execute(
                "SELECT 1 FROM visitors WHERE session_hash = ? AND session_expires > ?",
                (digest, now),
            ).fetchone()
        return row is not None

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send_page(start_page())
        elif path == "/start":
            self.send_page(start_page(ask_name=True))
        elif path in ("/portfolio", "/index.html"):
            if self.has_entry():
                self.send_page((ROOT / "index.html").read_bytes())
            else:
                self.redirect("/start")
        elif path in ASSETS:
            if path != "/style.css" and not self.has_entry():
                self.redirect("/start")
                return
            filename, media_type = ASSETS[path]
            self.send_content(HTTPStatus.OK, (ROOT / filename).read_bytes(), media_type, private=path != "/style.css")
        else:
            self.send_error(HTTPStatus.NOT_FOUND)

    do_HEAD = do_GET

    def do_POST(self):
        if urlsplit(self.path).path != "/start":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            self.send_error(HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 4096:
                self.send_error(HTTPStatus.BAD_REQUEST)
                return
            fields = parse_qs(self.rfile.read(length).decode("utf-8"), max_num_fields=4, errors="strict")
        except (ValueError, UnicodeDecodeError):
            self.send_error(HTTPStatus.BAD_REQUEST)
            return
        name = fields.get("name", [""])[0].strip()
        if not name or len(name) > 120 or not name.isprintable():
            self.send_page(
                start_page(ask_name=True, error="Enter a name between 1 and 120 characters.", name=name[:120]),
                HTTPStatus.BAD_REQUEST,
            )
            return

        try:
            if self.server.visitor_log_url:
                if not record_hosted_visit(self.server.visitor_log_url, name):
                    raise OSError("Hosted visitor log did not acknowledge the submission")
                token = new_hosted_session(self.server.session_key)
            else:
                token = token_urlsafe(32)
                digest = sha256(token.encode()).hexdigest()
                now = datetime.now(timezone.utc)
                with database(self.server.db_path) as connection, connection:
                    connection.execute(
                        "INSERT INTO visitors (name, visited_at, session_hash, session_expires) VALUES (?, ?, ?, ?)",
                        (name, now.isoformat(), digest, (now + SESSION_DURATION).isoformat()),
                    )
        except (sqlite3.Error, OSError, URLError):
            self.send_page(
                start_page(ask_name=True, error="The visitor log is unavailable. Please try again.", name=name),
                HTTPStatus.SERVICE_UNAVAILABLE,
            )
            return

        cookie = f"{COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={int(SESSION_DURATION.total_seconds())}"
        if self.server.secure_cookie:
            cookie += "; Secure"
        self.redirect("/portfolio", cookie)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    on_render = os.environ.get("RENDER") == "true"
    parser.add_argument("--host", default="0.0.0.0" if on_render else "127.0.0.1")
    parser.add_argument("--port", type=int, default=os.environ.get("PORT", "49319"))
    parser.add_argument("--visitor-log-url", default=os.environ.get("VISITOR_LOG_URL"))
    parser.add_argument("--database", type=Path, default=ROOT / ".visitor-data" / "visitors.sqlite3")
    parser.add_argument("--secure-cookie", action="store_true", help="Use when serving through HTTPS.")
    parser.add_argument("--list-visitors", action="store_true", help="Print the names and UTC timestamps locally.")
    args = parser.parse_args()

    if args.visitor_log_url:
        target = urlsplit(args.visitor_log_url)
        if target.scheme != "https" or not target.hostname or target.username or target.password:
            parser.error("--visitor-log-url must be an HTTPS endpoint without embedded credentials.")
    if on_render and not args.visitor_log_url:
        parser.error("Set VISITOR_LOG_URL to the durable visitor database service on Render.")
    if not args.visitor_log_url or args.list_visitors:
        initialize_database(args.database)
    if args.list_visitors:
        with database(args.database) as connection:
            for name, visited_at in connection.execute("SELECT name, visited_at FROM visitors ORDER BY id DESC"):
                print(f"{visited_at}\t{name}")
        return

    with ThreadingHTTPServer((args.host, args.port), PortfolioHandler) as server:
        server.db_path = args.database
        server.visitor_log_url = args.visitor_log_url
        server.session_key = token_bytes(32) if args.visitor_log_url else None
        server.secure_cookie = args.secure_cookie or on_render
        print(f"Portfolio entry page: http://{args.host}:{args.port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
