"""Web server for the chat and voice pages, and the JSON API behind them.

By default it only answers this computer. A team deployment sets the
environment variables below (see docs/deploy.md).
"""

from __future__ import annotations

from http import server as http_server
import json
import os
from pathlib import Path
from typing import Any
from urllib import parse

from corebot import bot as bot_lib

HTML = "text/html; charset=utf-8"
PAGES = {
    "/": ("chat.html", HTML),
    "/voice": ("voice.html", HTML),
    "/bubble": ("bubble.html", HTML),
    "/avatar.webp": ("avatar.webp", "image/webp"),
}
# Each page's stylesheet and script, plus the bubble's echo filter.
for _name in ("chat", "voice", "bubble"):
    PAGES[f"/{_name}.css"] = (f"{_name}.css", "text/css; charset=utf-8")
    PAGES[f"/{_name}.js"] = (f"{_name}.js", "text/javascript; charset=utf-8")
for _name in ("echo", "theme"):
    PAGES[f"/{_name}.js"] = (f"{_name}.js", "text/javascript; charset=utf-8")
STATIC = Path(__file__).resolve().parent / "static"
HOSTS = set(os.environ.get("COREBOT_HOSTS", "127.0.0.1,localhost").split(","))
# The header a sign-in proxy uses to say who is signed in (team mode only).
USER_HEADER = os.environ.get("COREBOT_USER_HEADER")
MAX_BODY = 25_000_000  # Bytes; room for a few attachments.
MAX_FILES = 5
PAGE_SIZE = 50


class HttpError(Exception):
    """An error to send back as JSON with an HTTP status."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def make_handler(bot: bot_lib.Bot) -> type[http_server.BaseHTTPRequestHandler]:
    """Returns a request handler class bound to a bot.

    Args:
        bot: The bot that answers messages.

    Returns:
        A handler class for `ThreadingHTTPServer`.
    """

    class Handler(http_server.BaseHTTPRequestHandler):
        """Serves the pages and the JSON API."""

        def send(
            self, status: int, body: Any, ctype: str = "application/json"
        ) -> None:
            data = (
                body if isinstance(body, bytes) else json.dumps(body).encode()
            )
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def check_origin(self) -> None:
            """Stops other websites open in the browser from using the bot."""
            host = (self.headers.get("Host") or "").split(":")[0]
            origin = self.headers.get("Origin")
            if host not in HOSTS or (
                origin and parse.urlsplit(origin).hostname not in HOSTS
            ):
                raise HttpError(403, "local only")

        def user(self) -> str:
            """Returns who is asking: 'local', or the signed-in team member."""
            if not USER_HEADER:
                return "local"
            user = self.headers.get(USER_HEADER, "")
            if not user:
                raise HttpError(401, "not signed in")
            return user

        def session(self, user: str, name: Any) -> str:
            """Returns the stored session name; team users get their own."""
            name = str(name or "web")
            return name if user == "local" else f"{user}:{name}"

        def body(self) -> dict[str, Any]:
            ctype = self.headers.get("Content-Type") or ""
            if not ctype.startswith("application/json"):
                raise HttpError(415, "send JSON")
            size = int(self.headers.get("Content-Length", 0))
            if size > MAX_BODY:
                raise HttpError(413, "too large")
            try:
                body = json.loads(self.rfile.read(size))
            except ValueError as e:
                raise HttpError(400, "body isn't valid JSON") from e
            if not isinstance(body, dict):
                raise HttpError(400, "send a JSON object")
            return body

        def do_GET(self) -> None:
            try:
                self.check_origin()
                url = parse.urlsplit(self.path)
                query = {k: v[0] for k, v in parse.parse_qs(url.query).items()}
                if url.path in PAGES:
                    name, ctype = PAGES[url.path]
                    return self.send(200, (STATIC / name).read_bytes(), ctype)
                if url.path == "/health":
                    return self.send(200, {"ok": True})
                if url.path == "/history":
                    return self.send(200, self.history(query))
                if url.path == "/memory":
                    return self.send(200, self.memory_view(query))
                self.send(404, {"error": "not found"})
            except HttpError as e:
                self.send(e.status, {"error": str(e)})

        def do_POST(self) -> None:
            try:
                self.check_origin()
                routes = {
                    "/chat": self.chat,
                    "/notes": self.notes,
                    "/memory": self.memory_change,
                }
                if self.path not in routes:
                    raise HttpError(403, "local only")
                user = self.user()
                self.send(200, routes[self.path](user, self.body()))
            except HttpError as e:
                self.send(e.status, {"error": str(e)})
            except (ValueError, TypeError) as e:  # Bad field values.
                self.send(400, {"error": str(e)})
            except RuntimeError as e:  # The claude CLI failed.
                self.send(502, {"error": str(e)})
            except Exception as e:  # noqa: BLE001 (always answer with JSON)
                self.send(500, {"error": f"internal error: {e}"})

        # ---------- routes ----------

        def chat(self, user: str, body: dict[str, Any]) -> dict[str, Any]:
            if "message" not in body:
                raise HttpError(400, 'send {"message": "..."}')
            return bot.chat(
                self.session(user, body.get("session")),
                user,
                str(body["message"]),
                voice=bool(body.get("voice")),
                files=[str(f) for f in body.get("files") or []][:MAX_FILES],
                meeting=bool(body.get("meeting")),
                personal=bool(body.get("personal")),
                greet=bool(body.get("greet")),
                parallel=self.parallel(body.get("parallel")),
            )

        def parallel(self, value: Any) -> int:
            # true means the default number of drafts.
            if value is True:
                return bot_lib.PARALLEL_DEFAULT
            if value in (None, False):
                return 0
            top = bot_lib.PARALLEL_MAX
            if not isinstance(value, int) or not 0 <= value <= top:
                raise HttpError(400, f"parallel must be true or 0 to {top}")
            return value

        def notes(self, user: str, body: dict[str, Any]) -> dict[str, str]:
            result = bot.save_meeting(
                self.session(user, body.get("session")), user
            )
            if "error" in result:
                raise HttpError(400, result["error"])
            return result

        def history(self, query: dict[str, str]) -> dict[str, Any]:
            user = self.user()
            try:
                before = int(query.get("before", 0))
                limit = min(int(query.get("limit", PAGE_SIZE)), 500)
            except ValueError as e:
                raise HttpError(400, "before and limit must be numbers") from e
            session = self.session(user, query.get("session"))
            turns, more = bot.memory.page(session, before, limit)
            return {"turns": turns, "more": more}

        def memory_view(self, query: dict[str, str]) -> dict[str, Any]:
            user = self.user()
            summary, _ = bot.memory.summary(
                self.session(user, query.get("session"))
            )
            return {
                "facts": bot.memory.fact_rows(user),
                "summary": summary,
                "notes": [
                    {
                        "session": n["session"].split(":", 1)[-1],
                        "time": n["time"],
                        "text": n["text"],
                    }
                    for n in bot.memory.notes(user, limit=20)
                ][::-1],
                "stats": bot.memory.stats(user),
            }

        def memory_change(
            self, user: str, body: dict[str, Any]
        ) -> dict[str, Any]:
            action = body.get("action")
            if action == "forget_fact":
                bot.memory.delete_fact(user, int(body.get("id", 0)))
                return {"ok": True}
            if action == "forget_all_facts":
                bot.memory.forget(user)
                return {"ok": True}
            if action == "clear_conversation":
                deleted = bot.memory.clear(
                    self.session(user, body.get("session"))
                )
                return {"ok": True, "deleted": deleted}
            raise HttpError(
                400,
                "action must be forget_fact, forget_all_facts or "
                "clear_conversation",
            )

        def log_message(self, *args: Any) -> None:
            del args  # Keep message contents out of the log.

    return Handler


def serve(bot: bot_lib.Bot, port: int = 8787) -> None:
    """Runs the server until interrupted.

    Args:
        bot: The bot that answers messages.
        port: Port to listen on.
    """
    bind = os.environ.get("COREBOT_BIND", "127.0.0.1")
    print(f"Corebot on http://{bind}:{port}  (voice: /voice)", flush=True)
    http_server.ThreadingHTTPServer(
        (bind, port), make_handler(bot)
    ).serve_forever()
