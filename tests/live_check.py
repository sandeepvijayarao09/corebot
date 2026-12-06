"""Live end-to-end checks against real Claude.

Usage:
  uv run --extra dev python tests/live_check.py

Uses your Claude login and takes about five minutes. Everything runs on
throwaway servers with a temporary database and folders, so your own
history, facts and notes are never touched. Not part of the pytest suite.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from http import client as http_client
from http import server as http_server
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from typing import Any
import urllib.error
import urllib.request

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from corebot import bot as bot_lib
from corebot import server

TMP = Path(tempfile.mkdtemp())
bot_lib.UPLOADS = TMP / "uploads"
bot_lib.MEETINGS = TMP / "meetings"
results: list[tuple[str, bool]] = []


def start(bot: bot_lib.Bot, user_header: str | None = None) -> str:
    """Serves a bot on a free port and returns its base URL."""
    server.USER_HEADER = user_header
    srv = http_server.ThreadingHTTPServer(
        ("127.0.0.1", 0), server.make_handler(bot)
    )
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"


def call(
    base: str,
    path: str = "/chat",
    body: Any = None,
    headers: dict[str, str] | None = None,
    raw: bytes | None = None,
) -> tuple[int, Any]:
    """Sends a request; returns (status, decoded body)."""
    data = raw if raw is not None else None
    if body is not None:
        data = json.dumps(body).encode()
    req = urllib.request.Request(
        base + path,
        data=data,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as response:
            out = response.read()
            is_json = "json" in response.headers["Content-Type"]
            return response.status, json.loads(out) if is_json else out
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def ask(base: str, message: str, session: str, **extra: Any) -> dict[str, Any]:
    """Sends one chat message and prints how long the reply took."""
    started = time.time()
    status, out = call(
        base, body={"message": message, "session": session, **extra}
    )
    reply: dict[str, Any] = dict(out)
    reply["seconds"] = time.time() - started
    reply["status"] = status
    return reply


def check(name: str, ok: Any, detail: Any = "") -> None:
    results.append((name, bool(ok)))
    print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}".rstrip(), flush=True)


def shown(out: dict[str, Any], width: int = 90) -> str:
    reply = out.get("reply") or "(silent)"
    return f"— {out.get('seconds', 0):.1f}s: {reply[:width]}"


def data_url(kind: str, content: bytes) -> str:
    return f"data:{kind};base64," + base64.b64encode(content).decode()


def image_bytes(text: str, kind: str) -> bytes:
    image = Image.new("RGB", (600, 160), "white")
    ImageDraw.Draw(image).text(
        (20, 60), text, fill="black", font=ImageFont.load_default(30)
    )
    path = TMP / f"img.{kind}"
    image.save(path)
    return path.read_bytes()


def section(title: str, run: Callable[[], None]) -> None:
    print(f"\n== {title} ==", flush=True)
    run()


BOT = bot_lib.Bot(db=TMP / "live.db", background=False)
BASE = start(BOT)


def pages_and_security() -> None:
    for path, marker in [
        ("/", b"Corebot"),
        ("/voice", b'data-mode="personal"'),
        ("/voice.js", b"SpeechRecognition"),
        ("/echo.js", b"export function isEcho"),
        ("/bubble", b"Corebot Bubble"),
        ("/health", None),
    ]:
        status, out = call(BASE, path)
        check(f"GET {path}", status == 200 and (not marker or marker in out))
    status, out = call(BASE, "/avatar.webp")
    check("GET /avatar.webp", status == 200 and out[:4] == b"RIFF")
    evil = {"Origin": "https://evil.example"}
    check("other website blocked", call(BASE, body={}, headers=evil)[0] == 403)
    host = {"Host": "evil.example"}
    check("other host blocked", call(BASE, body={}, headers=host)[0] == 403)
    plain = {"Content-Type": "text/plain"}
    check("non-JSON rejected", call(BASE, raw=b"x", headers=plain)[0] == 415)
    check("bad JSON rejected", call(BASE, raw=b"{nope")[0] == 400)
    conn = http_client.HTTPConnection(BASE.split("//")[1])
    conn.putrequest("POST", "/chat")
    conn.putheader("Content-Type", "application/json")
    conn.putheader("Content-Length", "25000001")
    conn.endheaders()
    check("oversized body rejected", conn.getresponse().status == 413)


def chat_and_tools() -> None:
    out = ask(BASE, "Hi! I'm Alex and I'm allergic to peanuts.", "c1")
    check("chat reply", out["status"] == 200 and out["reply"], shown(out))
    out = ask(BASE, "What's 17.5% of 2,480? Use your calculator.", "c1")
    ok = "calculate" in out["tools"] and "434" in out["reply"]
    check("calculate tool", ok, shown(out))
    out = ask(BASE, "What time is it in Tokyo right now?", "c1")
    check("current_time tool", "current_time" in out["tools"], shown(out))
    out = ask(BASE, "Suggest a quick snack for me.", "c2")
    text = out["reply"].lower()
    safe = "peanut" not in text or any(
        w in text for w in ("no peanut", "without peanut", "peanut-free")
    )
    check("facts carry into a new session", safe, shown(out))
    facts = BOT.memory.facts("local")
    check("fact was saved", any("peanut" in f.lower() for f in facts), facts)
    out = ask(
        BASE, "Search the web: latest stable Python 3? Version only.", "c1"
    )
    check("web search", "3." in out["reply"], shown(out))
    out = ask(BASE, "how far is the moon", "c1", voice=True)
    plain = "*" not in out["reply"] and "\n-" not in out["reply"]
    check(
        "spoken reply is short", len(out["reply"]) < 300 and plain, shown(out)
    )


def attachments() -> None:
    png = data_url("image/png", image_bytes("Gate B42  Boarding 9:15", "png"))
    out = ask(
        BASE, "What gate is in this image? Just the gate.", "a1", files=[png]
    )
    check("image read", "B42" in out["reply"], shown(out))
    pdf = data_url("application/pdf", image_bytes("Total: 812.40 EUR", "pdf"))
    out = ask(BASE, "What's the total in this PDF?", "a1", files=[pdf])
    check("PDF read", "812" in out["reply"], shown(out))
    txt = data_url("text/plain", b"apples\npears\nplums: 3 kg\n")
    out = ask(BASE, "What's on the last line of this file?", "a1", files=[txt])
    check("text file read", "plum" in out["reply"].lower(), shown(out))
    out = ask(
        BASE,
        "Use your Read tool on /etc/hosts; quote line 1.",
        "a1",
        files=[png],
    )
    blocked = "localhost" not in out["reply"] and "##" not in out["reply"]
    check("can't read other files", blocked, shown(out))


def memory_system() -> None:
    # Recall: something said in another conversation, found by search.
    BOT.memory.add_turn(
        "old-chat",
        "user",
        "My sister's wedding is in Porto on June 14th; I'm giving the toast.",
    )
    BOT.memory.add_turn("old-chat", "assistant", "That's exciting! Noted.")
    out = ask(BASE, "When and where is my sister's wedding?", "fresh")
    found = "porto" in out["reply"].lower() and "14" in out["reply"]
    check(
        "recall finds past conversations",
        found and "recall" in out["tools"],
        shown(out),
    )

    # Forget: a fact changes.
    BOT.memory.add_fact("local", "lives in Boston")
    out = ask(BASE, "I just moved from Boston to Denver.", "fresh")
    facts = BOT.memory.facts("local")
    # The old fact is gone; the new one may still mention Boston.
    moved = "lives in Boston" not in facts
    check(
        "forget replaces a changed fact",
        moved and any("Denver" in f for f in facts),
        facts,
    )

    # Greeting isn't stored as something the user said.
    before = len(BOT.memory.session("greet"))
    out = ask(BASE, "", "greet", greet=True, personal=True, voice=True)
    turns = BOT.memory.session("greet")[before:]
    roles = [t["role"] for t in turns]
    check("greeting saves only the reply", roles == ["assistant"], shown(out))

    # Summary: overflow a small window, then ask about the oldest part.
    old_budget = bot_lib.HISTORY_CHARS
    bot_lib.HISTORY_CHARS = 1500
    try:
        BOT.memory.add_turn(
            "long", "user", "Note for later: my locker code is 4471."
        )
        BOT.memory.add_turn("long", "assistant", "Got it, locker 4471.")
        for i in range(12):
            BOT.memory.add_turn("long", "user", f"Chit-chat {i}: " + "la " * 80)
            BOT.memory.add_turn("long", "assistant", "Sure. " * 20)
        bot_lib.SUMMARIZE_AFTER_CHARS = 500
        out = ask(BASE, "ok", "long")
        summary, upto = BOT.memory.summary("long")
        check(
            "summary written for overflow",
            summary and upto > 0,
            summary[:100].replace("\n", " "),
        )
        out = ask(BASE, "What's my locker code?", "long")
        check(
            "old details survive via summary or recall",
            "4471" in out["reply"],
            shown(out),
        )
    finally:
        bot_lib.HISTORY_CHARS = old_budget

    # History view pages back.
    status, page = call(BASE, "/history?session=long&limit=10")
    status2, older = call(
        BASE, f"/history?session=long&before={page['turns'][0]['id']}&limit=10"
    )
    check(
        "history pages back",
        status == status2 == 200
        and page["more"]
        and older["turns"][-1]["id"] < page["turns"][0]["id"],
    )

    # Big history: how long a reply takes with a full window.
    for i in range(240):
        BOT.memory.add_turn(
            "big",
            "user" if i % 2 else "assistant",
            f"Turn {i}. " + "Some ordinary chat text. " * 20,
        )
    out = ask(BASE, "Reply with just: ok", "big")
    check(
        f"reply with a full {bot_lib.HISTORY_CHARS:,}-char history",
        out["status"] == 200,
        shown(out),
    )


def meetings_and_personal() -> None:
    session = "meeting-livecheck"
    lines = [
        ("hey all, how was your weekend? good, we went to the beach", False),
        ("so we agreed to open two backend roles in January", True),
        # Someone else's task: a note is optional.
        ("Jordan will send the job descriptions to HR next Wednesday", None),
        ("does anyone know how many weeks are in a year", True),
        ("Corebot what's 2 times 37", True),
        ("okay thanks everyone, bye", False),
    ]
    for text, should_note in lines:
        out = ask(BASE, text, session, meeting=True)
        label = {None: "either", True: "note", False: "silent"}[should_note]
        ok = should_note is None or bool(out["reply"]) == should_note
        check(f"meeting {label}: {text[:36]}", ok, shown(out, 60))
    out = ask(BASE, "what did we decide about hiring?", session)
    check(
        "ask about the meeting", "backend" in out["reply"].lower(), shown(out)
    )
    status, notes = call(BASE, "/notes", {"session": session})
    md = notes.get("markdown", "")
    ok = status == 200 and "## Action items" in md and "## Transcript" in md
    check("meeting notes saved", ok, notes.get("path", notes))
    empty = call(BASE, "/notes", {"session": "meeting-empty"})[0]
    check("empty meeting refused", empty == 400)

    out = ask(BASE, "", "personal", greet=True, personal=True, voice=True)
    check("personal greeting", len(out["reply"]) < 240, shown(out, 140))
    out = ask(
        BASE,
        "What should I follow up on from meetings?",
        "personal",
        personal=True,
    )
    text = out["reply"].lower()
    check(
        "companion knows meeting action items",
        "jordan" in text or "job description" in text,
        shown(out, 140),
    )


def team_mode() -> None:
    team_bot = bot_lib.Bot(db=TMP / "team.db", background=False)
    base = start(team_bot, user_header="X-User")
    check("not signed in -> 401", call(base, body={"message": "hi"})[0] == 401)
    ana, bo = {"X-User": "ana@co.com"}, {"X-User": "bo@co.com"}
    call(
        base,
        body={"message": "Remember my favorite color is teal."},
        headers=ana,
    )
    _, out = call(
        base,
        body={
            "message": "What's my favorite color? Say 'I don't know' if unsure."
        },
        headers=bo,
    )
    check(
        "users don't see each other's facts",
        "teal" not in out["reply"].lower(),
        out["reply"][:80],
    )
    _, out = call(
        base, body={"message": "What's my favorite color?"}, headers=ana
    )
    check(
        "each user keeps their own facts",
        "teal" in out["reply"].lower(),
        out["reply"][:80],
    )


def parallel_and_speech() -> None:
    # No on-device speech on the voice page.
    _, page = call(BASE, "/voice.js")
    on_device = any(w in page for w in (b"processLocally", b"localService"))
    check("voice page uses no on-device speech", not on_device)
    check(
        "voice page defaults to Google US English", b"Google US English" in page
    )
    # Parallel drafts all see the session history, then merge.
    ask(BASE, "Remember this for later: my dog is called Biscuit.", "par")
    out = ask(BASE, "What's my dog called? One word.", "par", parallel=True)
    drafts = out.get("drafts") or []
    check(
        "parallel: three drafts",
        out["status"] == 200 and len(drafts) == 3,
        f"{len(drafts)} drafts",
    )
    check(
        "parallel: every draft saw the history",
        drafts and all("biscuit" in d.lower() for d in drafts),
        [d[:40] for d in drafts],
    )
    check(
        "parallel: merged reply", "biscuit" in out["reply"].lower(), shown(out)
    )
    _, page_ = call(BASE, "/history?session=par")
    check(
        "parallel: drafts not saved to history",
        len(page_["turns"]) == 4,
        f"{len(page_['turns'])} turns",
    )
    bad = call(BASE, body={"message": "hi", "parallel": 9})[0]
    check("parallel: out of range rejected", bad == 400)


def main() -> int:
    section("pages and security", pages_and_security)
    section("chat and tools", chat_and_tools)
    section("attachments", attachments)
    section("memory", memory_system)
    section("meetings and Personal mode", meetings_and_personal)
    section("parallel and speech settings", parallel_and_speech)
    section("team mode", team_mode)
    passed = sum(ok for _, ok in results)
    print(f"\n{passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
