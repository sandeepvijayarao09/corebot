"""The bot: one message in, one reply out.

Each turn builds a prompt from the instructions, what Corebot knows about
the user, a summary of older conversation and as much recent history as
fits, then asks Claude, runs any tools it asks for, and saves the turn.

With `parallel`, several drafts are written at the same time, each from a
different angle and each seeing the same history, then the normal turn
merges them into one reply.

Memory has three layers:
  * Recent history: the newest turns that fit in HISTORY_CHARS.
  * A running summary of everything older, rewritten in the background.
  * Everything ever said, searchable by Claude with the recall tool.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from collections.abc import Sequence
from concurrent import futures
import hashlib
import json
import os
from pathlib import Path
import re
import threading
from typing import Any

from corebot import llm
from corebot import memory as memory_lib
from corebot import tools as tools_lib

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
MEETINGS = DATA / "meetings"

# How much recent conversation Claude sees, in characters (about 4 per
# token). Older turns are summarized and stay searchable with `recall`.
HISTORY_CHARS = int(os.environ.get("COREBOT_HISTORY_CHARS", "120000"))
# How much older, unsummarized text builds up before the summary is updated.
SUMMARIZE_AFTER_CHARS = 8000
MAX_TOOL_ROUNDS = 5
RECALL_RESULTS = 8
# Parallel drafts: how many when a page just asks for "parallel", and the cap.
PARALLEL_DEFAULT = 3
PARALLEL_MAX = 5
# One angle per draft, so the drafts differ.
ANGLES = (
    "Answer directly and practically, as you normally would.",
    "Be the skeptic: look for mistakes, missing facts and shaky assumptions "
    "in the obvious answer, then answer.",
    "Look for a different approach or a better option the user may not have "
    "thought of, then answer.",
    "Be thorough: cover the edge cases and details, then answer.",
    "Be brief: the shortest answer that fully helps.",
)

FILE_TYPES = {
    "image/png": "png",
    "image/jpeg": "jpg",
    "image/webp": "webp",
    "image/gif": "gif",
    "application/pdf": "pdf",
    "text/plain": "txt",
    "text/markdown": "md",
    "text/csv": "csv",
}


def _prompt(name: str) -> str:
    return (ROOT / "prompts" / f"{name}.md").read_text().strip()


SYSTEM = _prompt("system")
PERSONAL = _prompt("personal")
VOICE = _prompt("voice")
MEETING = _prompt("meeting")
NOTES = _prompt("notes")
SUMMARY = _prompt("summary")
GREET = _prompt("greet")
DRAFT = _prompt("draft")
MERGE = _prompt("merge")


def _lines(turns: Sequence[dict[str, Any]]) -> str:
    """Formats turns as timestamped lines for summaries and notes."""
    return "\n".join(
        f"[{t['time'][:16]}] {t['role']}: {t['text']}" for t in turns
    )


class Bot:
    """Corebot's conversation loop, memory and meeting notes.

    Attributes:
        memory: The SQLite store for turns, facts, summaries and notes.
        llm: Anything with Claude's `reply` method (a fake in tests).
        background: Whether summaries are written on a background thread.
    """

    def __init__(
        self,
        db: Path = DATA / "corebot.db",
        model: Any = None,
        background: bool = True,
    ) -> None:
        """Opens the memory store.

        Args:
            db: Path of the SQLite database; created if missing.
            model: The model client; defaults to the claude CLI.
            background: False to write summaries inline (for tests).
        """
        self.memory = memory_lib.Memory(db)
        self.llm = model or llm.Claude()
        self.background = background
        self._locks: dict[str, threading.Lock] = {}
        self._summarizing: set[str] = set()
        self._summarizing_lock = threading.Lock()

    def _lock(self, user: str) -> threading.Lock:
        # One turn at a time per user; different users run in parallel.
        return self._locks.setdefault(user, threading.Lock())

    def chat(
        self,
        session: str,
        user: str,
        text: str,
        voice: bool = False,
        files: Sequence[str] = (),
        meeting: bool = False,
        personal: bool = False,
        greet: bool = False,
        parallel: int = 0,
    ) -> dict[str, Any]:
        """Answers one message.

        Args:
            session: The conversation this message belongs to.
            user: Who is talking; facts, files and search are scoped to them.
            text: What the user said or typed.
            voice: The reply will be spoken, so keep it short and plain.
            files: Attachments and screenshots as `data:` URLs.
            meeting: `text` is meeting transcript; an empty reply means
                stay quiet.
            personal: Companion mode, with recent meeting notes.
            greet: Ignore `text` and greet the user; the request itself
                isn't saved as something they said.
            parallel: How many drafts to write at the same time before
                the reply (capped at PARALLEL_MAX); 0 or 1 for none.
                Ignored in meetings and greetings.

        Returns:
            A dict with `reply` (str), `tools` (names of tools used) and
            `drafts` (the parallel drafts, empty without `parallel`).

        Raises:
            RuntimeError: The claude CLI failed.
        """
        text = GREET if greet else text.strip()
        if not text:
            return {
                "reply": "Say something and I'll answer.",
                "tools": [],
                "drafts": [],
            }
        with self._lock(user):
            window = self.memory.window(session, HISTORY_CHARS)
            # Search skips what Claude can already see.
            seen_from = window[0]["id"] if window else 1 << 62
            tools = self._tools(user, session, seen_from)
            system = self._system(user, session, voice, meeting, personal)
            paths = self.save_files(user, files)
            conversation = [
                {"role": t["role"], "text": t["text"]} for t in window
            ]
            conversation.append({"role": "user", "text": text})
            drafts = []
            if parallel > 1 and not (meeting or greet):
                drafts = self._drafts(system, conversation, paths, parallel)
            if drafts:
                system += f"\n\n{MERGE}\n" + "\n".join(
                    f'<draft n="{i}">\n{d}\n</draft>'
                    for i, d in enumerate(drafts, 1)
                )

            used: list[str] = []
            reply = "Sorry, I couldn't finish that."
            for _ in range(MAX_TOOL_ROUNDS):
                answer = self.llm.reply(
                    system, conversation, tools_lib.describe(tools), paths
                )
                if not answer.tool_calls:
                    # In a meeting, an empty reply means stay quiet.
                    reply = (
                        answer.text if meeting else answer.text or "(no reply)"
                    )
                    break
                for call in answer.tool_calls:
                    result = tools_lib.run(tools, call.name, call.args)
                    used.append(call.name)
                    args = json.dumps(call.args)
                    conversation.append(
                        {
                            "role": "assistant",
                            "text": f"(called {call.name} {args})",
                        }
                    )
                    conversation.append(
                        {
                            "role": "tool",
                            "text": f"{call.name} returned: {result}",
                        }
                    )

            if not greet:
                attached = f" [{len(paths)} file(s) attached]" if paths else ""
                role = "meeting" if meeting else "user"
                self.memory.add_turn(session, role, text + attached, user)
            if reply:
                self.memory.add_turn(session, "assistant", reply, user)
        self._summarize_later(session, user)
        return {"reply": reply, "tools": used, "drafts": drafts}

    def _drafts(
        self,
        system: str,
        conversation: Sequence[dict[str, str]],
        paths: Sequence[str],
        count: int,
    ) -> list[str]:
        """Writes up to PARALLEL_MAX drafts at the same time.

        Each draft is its own claude call with the same system prompt and
        history plus one angle. A draft that fails is left out.

        Returns:
            The drafts that came back, in angle order.
        """

        def one(angle: str) -> str:
            try:
                return self.llm.reply(
                    f"{system}\n\n{DRAFT} {angle}",
                    conversation,
                    "(none in a draft)",
                    paths,
                ).text
            except RuntimeError:
                return ""

        angles = ANGLES[: min(count, PARALLEL_MAX)]
        with futures.ThreadPoolExecutor(len(angles)) as pool:
            return [d for d in pool.map(one, angles) if d]

    def _system(
        self,
        user: str,
        session: str,
        voice: bool,
        meeting: bool,
        personal: bool,
    ) -> str:
        """Builds the system prompt for one turn."""
        parts = [SYSTEM]
        if meeting:
            parts.append(MEETING)
        elif personal:
            parts.append(PERSONAL)
        if voice and not meeting:
            parts.append(VOICE)
        facts = self.memory.facts(user)
        if facts:
            parts.append(
                "What you know about the user:\n"
                + "\n".join(f"- {f}" for f in facts)
            )
        summary, _ = self.memory.summary(session)
        if summary:
            parts.append(
                "Summary of the earlier part of this conversation, which you "
                f"can no longer see:\n<summary>\n{summary}\n</summary>"
            )
        if personal:
            for note in self.memory.notes(user):
                parts.append(
                    f'<meeting_notes date="{note["time"][:16]}">\n'
                    f"{note['text']}\n</meeting_notes>"
                )
        return "\n\n".join(parts)

    def _tools(
        self, user: str, session: str, seen_from: int
    ) -> dict[str, Callable[..., str]]:
        """Returns the tools for one turn, bound to this user."""

        def remember(fact: str) -> str:
            """Save a lasting fact about the user, e.g. 'is vegetarian'."""
            return self.memory.add_fact(user, fact)

        def forget(fact: str) -> str:
            """Delete saved facts containing these words, e.g. 'lives in'."""
            gone = self.memory.forget_matching(user, fact)
            return f"deleted: {gone}" if gone else "no saved fact matched"

        def recall(query: str) -> str:
            """Search all past conversations and meetings for these words."""
            hits = self.memory.search(
                user, query, RECALL_RESULTS, session, seen_from
            )
            if not hits:
                return "nothing found"
            return "\n".join(
                f"[{h['time'][:16]} · {h['session']}] {h['role']}: "
                f"{h['text'][:400]}"
                for h in hits
            )

        return {
            "calculate": tools_lib.calculate,
            "current_time": tools_lib.current_time,
            "remember": remember,
            "forget": forget,
            "recall": recall,
        }

    def _summarize_later(self, session: str, user: str) -> None:
        """Updates the session summary, on a thread unless in tests."""
        if self.background:
            threading.Thread(
                target=self.summarize, args=(session, user), daemon=True
            ).start()
        else:
            self.summarize(session, user)

    def summarize(self, session: str, user: str) -> bool:
        """Folds turns that no longer fit the window into the summary.

        Does nothing until enough older text has built up, or while another
        summary of the same session is being written.

        Args:
            session: The conversation to summarize.
            user: Its owner.

        Returns:
            True if the summary was updated.
        """
        with self._summarizing_lock:
            if session in self._summarizing:
                return False
            self._summarizing.add(session)
        try:
            window = self.memory.window(session, HISTORY_CHARS)
            if not window:
                return False
            summary, upto = self.memory.summary(session)
            older = self.memory.between(session, upto, window[0]["id"])
            if sum(len(t["text"]) for t in older) < SUMMARIZE_AFTER_CHARS:
                return False
            new = self.llm.reply(
                SUMMARY,
                [
                    {"role": "previous summary", "text": summary or "(none)"},
                    {"role": "turns to add", "text": _lines(older)},
                ],
                "(no tools)",
            ).text
            if not new:
                return False
            self.memory.set_summary(session, user, new, older[-1]["id"])
            return True
        finally:
            with self._summarizing_lock:
                self._summarizing.discard(session)

    def save_files(self, user: str, files: Sequence[str]) -> list[str]:
        """Writes attachments to disk so Claude can read them.

        Args:
            user: The owner; each user has their own set of files.
            files: `data:` URLs. Types not in FILE_TYPES are skipped.

        Returns:
            Paths of the saved files.
        """
        tag = hashlib.sha256(user.encode()).hexdigest()[:16]
        paths = []
        for i, url in enumerate(files):
            kind = url[5 : url.find(";")] if url.startswith("data:") else ""
            if kind in FILE_TYPES:
                UPLOADS.mkdir(parents=True, exist_ok=True)
                path = UPLOADS / f"{tag}-{i}.{FILE_TYPES[kind]}"
                path.write_bytes(base64.b64decode(url.split(",", 1)[1]))
                paths.append(str(path))
        return paths

    def save_meeting(self, session: str, user: str) -> dict[str, str]:
        """Writes notes for a meeting and saves them to data/meetings/.

        Args:
            session: The meeting's session.
            user: Its owner.

        Returns:
            `markdown`, `path` and `name` of the saved notes, or `error`
            if nothing was heard.
        """
        turns = self.memory.session(session)
        heard = [t for t in turns if t["role"] == "meeting"]
        if not heard:
            return {"error": "nothing was heard in this meeting yet"}
        transcript = "\n".join(
            f"[{t['time'][11:16]}] "
            f"{'Corebot: ' if t['role'] == 'assistant' else ''}{t['text']}"
            for t in turns
        )
        with self._lock(user):
            notes = self.llm.reply(
                NOTES,
                [{"role": "transcript", "text": transcript}],
                "(no tools)",
            ).text
        markdown = (
            f"# Meeting notes, {heard[0]['time'][:16]}\n\n{notes}\n\n"
            f"## Transcript\n\n{transcript}\n"
        )
        MEETINGS.mkdir(parents=True, exist_ok=True)
        path = MEETINGS / (re.sub(r"[^\w-]+", "-", session).strip("-") + ".md")
        path.write_text(markdown)
        # Personal mode reads these, so it knows what happened.
        self.memory.add_note(user, session, notes)
        return {"markdown": markdown, "path": str(path), "name": path.name}
