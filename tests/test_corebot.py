"""Unit tests. Claude is replaced by a fake, so these need no network."""

from __future__ import annotations

import base64
from http import server as http_server
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any
import urllib.error
import urllib.request

import pytest

from corebot import bot as bot_lib
from corebot import llm
from corebot import memory as memory_lib
from corebot import server
from corebot import tools


class FakeClaude:
    """Returns scripted replies and records what it was sent."""

    def __init__(self, *replies: llm.Reply) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def reply(self, system, conversation, tool_text, files=()):
        self.calls.append(
            {
                "system": system,
                "conversation": list(conversation),
                "tools": tool_text,
                "files": list(files),
            }
        )
        return self.replies.pop(0)


def say(text: str) -> llm.Reply:
    return llm.Reply(text)


def use(name: str, **args: Any) -> llm.Reply:
    return llm.Reply("", [llm.ToolCall(name, args)])


def data_url(kind: str, content: bytes) -> str:
    return f"data:{kind};base64," + base64.b64encode(content).decode()


@pytest.fixture
def make(tmp_path, monkeypatch):
    """Builds a Bot with a fake Claude, writing only to tmp_path."""
    monkeypatch.setattr(bot_lib, "UPLOADS", tmp_path / "uploads")
    monkeypatch.setattr(bot_lib, "MEETINGS", tmp_path / "meetings")

    def _make(*replies):
        fake = FakeClaude(*replies)
        bot = bot_lib.Bot(db=tmp_path / "t.db", model=fake, background=False)
        return bot, fake

    return _make


# ---------- conversation ----------


def test_reply_and_history(make):
    bot, fake = make(say("Hi Sam!"), say("You're Sam."))
    assert bot.chat("s", "u", "I'm Sam")["reply"] == "Hi Sam!"
    bot.chat("s", "u", "who am I?")
    sent = [m["text"] for m in fake.calls[1]["conversation"]]
    assert sent == ["I'm Sam", "Hi Sam!", "who am I?"]


def test_empty_message_skips_model(make):
    bot, fake = make()
    assert "Say something" in bot.chat("s", "u", "   ")["reply"]
    assert fake.calls == []


def test_tool_loop(make):
    bot, fake = make(
        use("calculate", expression="64.5 * 0.18 / 3"), say("About 3.87.")
    )
    result = bot.chat("s", "u", "tip?")
    assert result == {
        "reply": "About 3.87.",
        "tools": ["calculate"],
        "drafts": [],
    }
    last = fake.calls[1]["conversation"][-1]["text"]
    assert "calculate returned: 3.86" in last


def test_tool_errors_go_back_to_model(make):
    bot, fake = make(
        use("calculate", expression="__import__('os')"), use("nope"), say("ok")
    )
    bot.chat("s", "u", "x")
    assert "returned: error" in fake.calls[1]["conversation"][-1]["text"]
    assert "no tool named nope" in fake.calls[2]["conversation"][-1]["text"]


def test_voice_asks_for_short_spoken_reply(make):
    bot, fake = make(say("Thirty-six."), say("ok"))
    bot.chat("s", "u", "15% of 240", voice=True)
    bot.chat("s", "u", "thanks")
    assert "spoken" in fake.calls[0]["system"]
    assert "spoken" not in fake.calls[1]["system"]


def test_greeting_is_not_saved_as_something_the_user_said(make):
    bot, fake = make(say("Hey!"))
    bot.chat("personal", "u", "", greet=True, personal=True)
    assert "tapped to talk" in fake.calls[0]["conversation"][-1]["text"]
    turns = bot.memory.session("personal")
    assert [(t["role"], t["text"]) for t in turns] == [("assistant", "Hey!")]


# ---------- memory: history window, summaries, recall, facts ----------


def test_window_keeps_newest_turns_within_budget(make, monkeypatch):
    monkeypatch.setattr(bot_lib, "HISTORY_CHARS", 300)
    bot, fake = make(say("ok"))
    for i in range(20):
        bot.memory.add_turn("s", "user", f"message {i:02d} " + "x" * 40, "u")
    bot.chat("s", "u", "latest")
    sent = [m["text"] for m in fake.calls[0]["conversation"]]
    assert sent[-1] == "latest"
    assert sent[-2].startswith("message 19")  # Newest history is kept...
    assert not any(t.startswith("message 00") for t in sent)  # ...oldest not.
    assert len("".join(sent)) < 400


def test_older_turns_are_summarized_and_the_summary_is_used(make, monkeypatch):
    monkeypatch.setattr(bot_lib, "HISTORY_CHARS", 500)
    monkeypatch.setattr(bot_lib, "SUMMARIZE_AFTER_CHARS", 200)
    bot, fake = make(say("ok"), say("- User is planning a trip to Lisbon"))
    bot.memory.add_turn("s", "user", "I'm planning a trip to Lisbon " * 10, "u")
    for i in range(10):
        bot.memory.add_turn("s", "user", f"filler {i} " + "y" * 60, "u")
    bot.chat("s", "u", "hello")  # The second fake reply writes the summary.
    assert fake.calls[1]["conversation"][0]["role"] == "previous summary"
    assert "Lisbon" in fake.calls[1]["conversation"][1]["text"]
    summary, upto = bot.memory.summary("s")
    assert "Lisbon" in summary and upto > 0

    fake.replies.append(say("Have a great trip."))
    bot.chat("s", "u", "any tips?")
    assert "trip to Lisbon" in fake.calls[2]["system"]


def test_summary_waits_until_enough_old_text(make, monkeypatch):
    monkeypatch.setattr(bot_lib, "HISTORY_CHARS", 10_000)
    bot, fake = make(say("ok"))
    bot.chat("s", "u", "short chat")
    assert len(fake.calls) == 1  # No summary call.
    assert bot.memory.summary("s") == ("", 0)


def test_recall_searches_past_conversations_of_this_user_only(make):
    bot, fake = make(use("recall", query="Lisbon hotel"), say("You said..."))
    bot.memory.add_turn("old", "user", "Book the Lisbon hotel near Alfama", "u")
    bot.memory.add_turn("old", "user", "Unrelated: buy milk", "u")
    bot.memory.add_turn("x", "user", "Someone else's Lisbon hotel", "other")
    bot.chat("new", "u", "which hotel did I want?")
    result = fake.calls[1]["conversation"][-1]["text"]
    assert "Alfama" in result
    assert "milk" not in result and "Someone else" not in result


def test_recall_skips_what_claude_already_sees(make):
    bot, fake = make(use("recall", query="Alfama"), say("ok"))
    bot.memory.add_turn("s", "user", "Alfama is lovely", "u")
    bot.chat("s", "u", "remind me")
    assert "nothing found" in fake.calls[1]["conversation"][-1]["text"]


def test_facts_remembered_across_sessions(make):
    bot, fake = make(
        use("remember", fact="is vegetarian"), say("Noted."), say("Lentils.")
    )
    bot.chat("one", "u", "I'm vegetarian")
    bot.chat("two", "u", "suggest a dinner")
    assert "is vegetarian" in fake.calls[2]["system"]
    assert fake.calls[2]["conversation"][0]["text"] == "suggest a dinner"


def test_forget_tool_removes_matching_facts(make):
    bot, _ = make(use("forget", fact="lives in"), say("Updated."))
    bot.memory.add_fact("u", "lives in Boston")
    bot.memory.add_fact("u", "likes tea")
    bot.chat("s", "u", "I moved, forget where I live")
    assert bot.memory.facts("u") == ["likes tea"]


def test_clear_deletes_a_conversation_and_its_index(tmp_path):
    memory = memory_lib.Memory(tmp_path / "m.db")
    memory.add_turn("s", "user", "secret plan alpha", "u")
    memory.set_summary("s", "u", "summary", 1)
    assert memory.clear("s") == 1
    assert memory.search("u", "alpha") == []
    assert memory.summary("s") == ("", 0)


def test_page_scrolls_back_through_history(tmp_path):
    memory = memory_lib.Memory(tmp_path / "m.db")
    for i in range(7):
        memory.add_turn("s", "user", f"t{i}")
    newest, more = memory.page("s", limit=3)
    assert [t["text"] for t in newest] == ["t4", "t5", "t6"] and more
    older, more = memory.page("s", before=newest[0]["id"], limit=3)
    assert [t["text"] for t in older] == ["t1", "t2", "t3"] and more
    oldest, more = memory.page("s", before=older[0]["id"], limit=3)
    assert [t["text"] for t in oldest] == ["t0"] and not more


def test_old_databases_are_upgraded(tmp_path):
    db = sqlite3.connect(tmp_path / "old.db")
    db.executescript("""
        CREATE TABLE turns (id INTEGER PRIMARY KEY AUTOINCREMENT,
          session TEXT NOT NULL,
          role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
          text TEXT NOT NULL, summarized INTEGER NOT NULL DEFAULT 0,
          created TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE TABLE summaries (session TEXT PRIMARY KEY, text TEXT);
        INSERT INTO turns (session, role, text)
          VALUES ('s', 'user', 'old message about kayaks');
        INSERT INTO turns (session, role, text)
          VALUES ('ana@co.com:s', 'user', 'team message');
    """)
    db.commit()
    db.close()
    memory = memory_lib.Memory(tmp_path / "old.db")
    memory.add_turn("s", "meeting", "new role works")
    texts = [t["text"] for t in memory.session("s")]
    assert texts == ["old message about kayaks", "new role works"]
    assert memory.search("local", "kayaks")  # Old turns are searchable.
    assert memory.search("ana@co.com", "team")  # Owners recovered.


# ---------- attachments ----------


def test_attachments_are_saved_and_shown_to_claude(make):
    bot, fake = make(say("That's your editor."), say("ok"))
    bot.chat(
        "s",
        "u",
        "what's this?",
        files=[
            data_url("image/jpeg", b"jpg"),
            data_url("application/pdf", b"pdf"),
            data_url("application/x-sh", b"rm -rf"),
        ],
    )
    bot.chat("s", "u", "thanks")
    sent = fake.calls[0]["files"]
    assert [Path(f).read_bytes() for f in sent] == [b"jpg", b"pdf"]
    assert fake.calls[1]["files"] == []


def test_claude_adapter_lets_claude_read_only_the_attachments():
    sent: dict[str, Any] = {}

    def fake_cli(args, prompt):
        sent.update(args=args, prompt=prompt)
        return {"structured_output": {"reply": "hi", "tool_calls": []}}

    llm.Claude(run=fake_cli).reply(
        "sys",
        [{"role": "user", "text": "look"}],
        "",
        files=["/x/a.jpg", "/x/b.pdf"],
    )
    assert "Read(//x/a.jpg)" in sent["args"]
    assert "Read(//x/b.pdf)" in sent["args"]
    assert "/x/b.pdf" in sent["prompt"]


def test_claude_adapter_parses_tool_calls():
    sent: dict[str, Any] = {}

    def fake_cli(args, prompt):
        sent.update(args=args, prompt=prompt)
        call = {"name": "calculate", "arguments_json": '{"expression": "2+2"}'}
        return {"structured_output": {"reply": "", "tool_calls": [call]}}

    reply = llm.Claude(run=fake_cli).reply(
        "sys", [{"role": "user", "text": "2+2?"}], "- calculate(expression)"
    )
    assert reply.tool_calls == [
        llm.ToolCall("calculate", {"expression": "2+2"})
    ]
    assert "--json-schema" in sent["args"]
    assert sent["prompt"] == "user: 2+2?"


def test_tool_descriptions_show_plain_types():
    def remember(fact: str) -> str:
        """Save a fact."""
        return fact

    assert tools.describe({"remember": remember}) == (
        "- remember(fact: str) -> str: Save a fact."
    )


def test_calculator_is_safe():
    assert tools.calculate("sqrt(16) + 2**3") == "12.0"
    for bad in ["__import__('os')", "open('x')", "9**999", "a+1"]:
        with pytest.raises((ValueError, SyntaxError)):
            tools.calculate(bad)


# ---------- meetings and Personal mode ----------


def test_meeting_mode_stays_quiet_unless_useful(make):
    bot, fake = make(say(""), say("Q3 revenue was $4.2M."))
    quiet = bot.chat("m", "u", "how was everyone's weekend", meeting=True)
    assert quiet["reply"] == ""
    asked = bot.chat("m", "u", "Corebot what was Q3 revenue", meeting=True)
    assert asked["reply"].startswith("Q3")
    assert "quietly listening" in fake.calls[0]["system"]
    roles = [t["role"] for t in bot.memory.session("m")]
    assert roles == ["meeting", "meeting", "assistant"]


def test_meeting_notes_are_saved(make, tmp_path):
    bot, _ = make(say(""), say("## Decisions\n- Ship Friday"))
    assert "error" in bot.save_meeting("m1", "u")  # Nothing heard yet.
    bot.chat("m1", "u", "we agreed to ship on Friday", meeting=True)
    out = bot.save_meeting("m1", "u")
    saved = (tmp_path / "meetings" / "m1.md").read_text()
    assert out["markdown"] == saved
    assert "Ship Friday" in saved and "ship on Friday" in saved


def test_personal_mode_knows_recent_meetings(make):
    bot, fake = make(
        say(""),
        say("## Action items\n- [ ] Sam: send deck, by Friday"),
        say("Send the deck by Friday."),
    )
    bot.chat("m1", "u", "Sam sends the deck by Friday", meeting=True)
    bot.save_meeting("m1", "u")
    bot.chat("personal", "u", "what do I owe?", personal=True, voice=True)
    system = fake.calls[2]["system"]
    assert "personal companion" in system
    assert "send deck, by Friday" in system and "spoken" in system
    assert bot.memory.notes("someone-else") == []


# ---------- web server ----------


@pytest.fixture
def serve_bot(make, monkeypatch):
    """Starts servers on free ports; yields a function returning one."""
    servers = []

    def _serve(*replies, user_header=None):
        monkeypatch.setattr(server, "USER_HEADER", user_header)
        bot, fake = make(*replies)
        srv = http_server.ThreadingHTTPServer(
            ("127.0.0.1", 0), server.make_handler(bot)
        )
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        servers.append(srv)
        return f"http://127.0.0.1:{srv.server_port}", bot, fake

    yield _serve
    for srv in servers:
        srv.shutdown()


def request(url, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", **(headers or {})},
    )
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read())


def status_of(url, body=None, headers=None):
    with pytest.raises(urllib.error.HTTPError) as e:
        request(url, body, headers)
    return e.value.code


def test_server_pages_and_chat(serve_bot):
    base, _, _ = serve_bot(say("pong"))
    assert b"Corebot" in urllib.request.urlopen(base + "/").read()
    voice_page = urllib.request.urlopen(base + "/voice").read()
    bubble = urllib.request.urlopen(base + "/bubble").read()
    assert b"Corebot Bubble" in bubble
    assert b'src="/voice.js"' in voice_page
    voice_js = urllib.request.urlopen(base + "/voice.js")
    assert voice_js.headers["Content-Type"].startswith("text/javascript")
    assert b"SpeechRecognition" in voice_js.read()
    # Every script and stylesheet the pages link to is served.
    for name in ("chat", "voice", "bubble"):
        css = urllib.request.urlopen(f"{base}/{name}.css")
        assert css.headers["Content-Type"].startswith("text/css")
    echo = urllib.request.urlopen(base + "/echo.js").read()
    assert b"export function isEcho" in echo
    theme = urllib.request.urlopen(base + "/theme.js").read()
    assert b"corebotTheme" in theme
    assert b'id="theme"' in voice_page
    avatar = urllib.request.urlopen(base + "/avatar.webp")
    assert avatar.headers["Content-Type"] == "image/webp"
    assert request(base + "/chat", {"message": "ping"})["reply"] == "pong"


@pytest.mark.parametrize(
    ("headers", "code"),
    [
        ({"Origin": "https://evil.example"}, 403),
        ({"Host": "evil.example"}, 403),
        ({"Content-Type": "text/plain"}, 415),
    ],
)
def test_server_rejects_other_websites(serve_bot, headers, code):
    base, _, fake = serve_bot()
    assert status_of(base + "/chat", {"message": "x"}, headers) == code
    assert fake.calls == []


def test_server_rejects_bad_input(serve_bot):
    base, _, _ = serve_bot()
    assert status_of(base + "/chat", {"no": "message"}) == 400
    assert status_of(base + "/memory", {"action": "explode"}) == 400
    bad_id = {"action": "forget_fact", "id": "x"}
    assert status_of(base + "/memory", bad_id) == 400
    assert status_of(base + "/history?before=abc") == 400


def test_history_and_memory_endpoints(serve_bot):
    base, bot, _ = serve_bot()
    for i in range(60):
        bot.memory.add_turn("personal", "user", f"turn {i}")
    bot.memory.add_fact("local", "likes tea")
    page = request(base + "/history?session=personal")
    assert len(page["turns"]) == 50 and page["more"]
    first = page["turns"][0]["id"]
    older = request(base + f"/history?session=personal&before={first}")
    assert len(older["turns"]) == 10 and not older["more"]

    view = request(base + "/memory?session=personal")
    assert view["facts"][0]["text"] == "likes tea"
    assert view["stats"]["turns"] == 60

    fact_id = view["facts"][0]["id"]
    request(base + "/memory", {"action": "forget_fact", "id": fact_id})
    assert bot.memory.facts("local") == []
    cleared = request(
        base + "/memory",
        {"action": "clear_conversation", "session": "personal"},
    )
    assert cleared["deleted"] == 60


def test_team_mode_keeps_users_apart(serve_bot):
    base, bot, fake = serve_bot(
        say("hi ana"), say("hi bo"), user_header="X-User"
    )
    assert status_of(base + "/chat", {"message": "ping"}) == 401
    assert status_of(base + "/history") == 401
    ana, bo = {"X-User": "ana@co.com"}, {"X-User": "bo@co.com"}
    request(base + "/chat", {"message": "ana's secret", "session": "web"}, ana)
    request(base + "/chat", {"message": "ping", "session": "web"}, bo)
    assert fake.calls[1]["conversation"] == [{"role": "user", "text": "ping"}]
    bo_view = request(base + "/history?session=web", headers=bo)
    assert "ana's secret" not in json.dumps(bo_view)
    assert bot.memory.search("bo@co.com", "secret") == []


# ---------- parallel drafts ----------


def test_parallel_drafts_see_history_then_merge(make):
    bot, fake = make(
        say("Hi"), say("draft"), say("draft"), say("draft"), say("final")
    )
    bot.chat("s", "u", "I'm Sam")
    result = bot.chat("s", "u", "plan my day", parallel=3)
    assert result["reply"] == "final"
    assert result["drafts"] == ["draft", "draft", "draft"]
    drafts, merge = fake.calls[1:4], fake.calls[4]
    # Every draft sees the same history, with its own angle and no tools.
    for call in drafts:
        texts = [m["text"] for m in call["conversation"]]
        assert texts == ["I'm Sam", "Hi", "plan my day"]
        assert call["tools"] == "(none in a draft)"
    angles = {
        next(a for a in bot_lib.ANGLES if a in c["system"]) for c in drafts
    }
    assert len(angles) == 3
    # The merge turn gets the drafts and the normal tools.
    assert merge["system"].count("<draft n=") == 3
    assert "calculate" in merge["tools"]
    # Only the question and the final reply are saved.
    saved = [t["text"] for t in bot.memory.session("s")]
    assert saved == ["I'm Sam", "Hi", "plan my day", "final"]


def test_parallel_is_capped_and_skips_failed_drafts(make):
    class Flaky(FakeClaude):
        def reply(self, system, conversation, tool_text, files=()):
            if "skeptic" in system and "<draft" not in system:
                raise RuntimeError("boom")
            return super().reply(system, conversation, tool_text, files)

    bot, _ = make()
    flaky = Flaky(*[say("d")] * 4, say("final"))
    bot.llm = flaky
    result = bot.chat("s", "u", "hi", parallel=99)
    assert len(flaky.calls) == bot_lib.PARALLEL_MAX  # 4 drafts + merge
    assert result["drafts"] == ["d"] * 4
    assert result["reply"] == "final"


def test_parallel_ignored_in_meetings_and_greetings(make):
    bot, fake = make(say(""), say("Hello!"))
    assert bot.chat("m", "u", "talk", meeting=True, parallel=3)["drafts"] == []
    assert bot.chat("p", "u", "", greet=True, parallel=3)["drafts"] == []
    assert len(fake.calls) == 2


def test_server_parallel_field(serve_bot):
    base, _, _ = serve_bot(say("d"), say("d"), say("d"), say("final"))
    body = request(base + "/chat", {"message": "hi", "parallel": True})
    assert body["drafts"] == ["d", "d", "d"]
    assert body["reply"] == "final"
    assert status_of(base + "/chat", {"message": "hi", "parallel": 9}) == 400
