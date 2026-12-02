"""SQLite memory for Corebot.

Tables:
  turns: Everything said, per session and user. Indexed for full-text
    search in turns_fts, kept in sync by triggers.
  summaries: A running summary of the older part of each long session.
  facts: Lasting things about a user, such as "is vegetarian".
  notes: Saved meeting notes.
"""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3
import threading
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS turns (
  id INTEGER PRIMARY KEY,
  session TEXT,
  role TEXT,
  text TEXT,
  created TEXT DEFAULT (datetime('now', 'localtime')),
  user_id TEXT DEFAULT 'local'
);
CREATE INDEX IF NOT EXISTS turns_session ON turns (session, id);
CREATE TABLE IF NOT EXISTS facts (
  id INTEGER PRIMARY KEY,
  user_id TEXT,
  text TEXT,
  UNIQUE (user_id, text)
);
CREATE TABLE IF NOT EXISTS notes (
  session TEXT PRIMARY KEY,
  user_id TEXT,
  text TEXT,
  created TEXT DEFAULT (datetime('now', 'localtime'))
);
CREATE TABLE IF NOT EXISTS summaries (
  session TEXT PRIMARY KEY,
  user_id TEXT,
  text TEXT,
  upto_id INTEGER
);
CREATE VIRTUAL TABLE IF NOT EXISTS turns_fts
  USING fts5(text, content='turns', content_rowid='id');
CREATE TRIGGER IF NOT EXISTS turns_ai AFTER INSERT ON turns BEGIN
  INSERT INTO turns_fts (rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS turns_ad AFTER DELETE ON turns BEGIN
  INSERT INTO turns_fts (turns_fts, rowid, text)
  VALUES ('delete', old.id, old.text);
END;
"""

# Version 0.1 only allowed user/assistant roles and had an unused table.
_UPGRADE_FROM_0_1 = """
ALTER TABLE turns RENAME TO turns_old;
CREATE TABLE turns (
  id INTEGER PRIMARY KEY,
  session TEXT,
  role TEXT,
  text TEXT,
  created TEXT DEFAULT (datetime('now', 'localtime'))
);
INSERT INTO turns SELECT id, session, role, text, created FROM turns_old;
DROP TABLE turns_old;
DROP TABLE IF EXISTS summaries;
"""

Turn = dict[str, Any]


class Memory:
    """A thread-safe store for one Corebot database."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        self._upgrade()
        self.db.executescript(_SCHEMA)
        # turns_fts reads its rows from turns, so count the index itself.
        indexed = self.db.execute(
            "SELECT count(*) FROM turns_fts_docsize"
        ).fetchone()
        total = self.db.execute("SELECT count(*) FROM turns").fetchone()
        if indexed[0] < total[0]:  # Turns saved before search existed.
            self.db.execute(
                "INSERT INTO turns_fts (turns_fts) VALUES ('rebuild')"
            )
        self.db.commit()

    def _upgrade(self) -> None:
        """Brings databases from older versions up to date, keeping rows."""
        old = self.db.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'turns'"
        ).fetchone()
        if old and "CHECK" in old[0]:
            self.db.executescript(_UPGRADE_FROM_0_1)
        columns = [c[1] for c in self.db.execute("PRAGMA table_info(turns)")]
        if columns and "user_id" not in columns:
            # Before 0.4, turns didn't record whose they were. Team sessions
            # are stored as '<user>:<session>', so the owner can be recovered.
            self.db.execute(
                "ALTER TABLE turns ADD COLUMN user_id TEXT DEFAULT 'local'"
            )
            self.db.execute(
                "UPDATE turns SET user_id = "
                "substr(session, 1, instr(session, ':') - 1) "
                "WHERE instr(session, ':') > 0"
            )

    def _q(self, sql: str, args: tuple[Any, ...] = ()) -> list[Any]:
        with self._lock:
            rows = self.db.execute(sql, args).fetchall()
            self.db.commit()
            return rows

    # ---------- conversation ----------

    def add_turn(
        self, session: str, role: str, text: str, user: str = "local"
    ) -> None:
        """Saves one turn.

        Args:
            session: The conversation it belongs to.
            role: 'user', 'assistant' or 'meeting' (meeting transcript).
            text: What was said.
            user: Whose conversation it is.
        """
        self._q(
            "INSERT INTO turns (session, role, text, user_id) "
            "VALUES (?, ?, ?, ?)",
            (session, role, text, user),
        )

    def window(self, session: str, max_chars: int) -> list[Turn]:
        """Returns the newest turns of a session that fit in a budget.

        Args:
            session: The conversation.
            max_chars: Budget in characters. The newest turn is always
                included, even if it's longer.

        Returns:
            Turns as dicts with `id`, `role` and `text`, oldest first.
        """
        picked: list[Turn] = []
        used = 0
        rows = self._q(
            "SELECT id, role, text FROM turns WHERE session = ? "
            "ORDER BY id DESC",
            (session,),
        )
        for turn_id, role, text in rows:
            used += len(text) + 20  # Plus the role label and spacing.
            if picked and used > max_chars:
                break
            picked.append({"id": turn_id, "role": role, "text": text})
        return picked[::-1]

    def page(
        self, session: str, before: int = 0, limit: int = 50
    ) -> tuple[list[Turn], bool]:
        """Returns one page of a session for scrolling back through it.

        Args:
            session: The conversation.
            before: Only turns with a smaller id; 0 for the newest page.
            limit: Most turns to return.

        Returns:
            The turns (with `id`, `role`, `text`, `time`), oldest first, and
            whether older turns exist.
        """
        rows = self._q(
            "SELECT id, role, text, created FROM turns "
            "WHERE session = ? AND (? = 0 OR id < ?) "
            "ORDER BY id DESC LIMIT ?",
            (session, before, before, limit + 1),
        )
        turns = [
            {"id": i, "role": r, "text": t, "time": c}
            for i, r, t, c in rows[:limit]
        ]
        return turns[::-1], len(rows) > limit

    def session(self, session: str) -> list[Turn]:
        """Returns every turn of a session, oldest first, with times."""
        rows = self._q(
            "SELECT role, text, created FROM turns WHERE session = ? "
            "ORDER BY id",
            (session,),
        )
        return [{"role": r, "text": t, "time": c} for r, t, c in rows]

    def between(self, session: str, after: int, before: int) -> list[Turn]:
        """Returns a session's turns with after < id < before, oldest first."""
        rows = self._q(
            "SELECT id, role, text, created FROM turns "
            "WHERE session = ? AND id > ? AND id < ? ORDER BY id",
            (session, after, before),
        )
        return [
            {"id": i, "role": r, "text": t, "time": c} for i, r, t, c in rows
        ]

    def search(
        self,
        user: str,
        query: str,
        limit: int = 8,
        skip_session: str = "",
        skip_from: int = 0,
    ) -> list[Turn]:
        """Searches everything a user has said or heard.

        Args:
            user: Whose turns to search.
            query: Words to look for; a turn matching any of them counts,
                and turns matching more and rarer words rank first.
            limit: Most results to return.
            skip_session: With `skip_from`, leaves out turns the model can
                already see: those in this session from that id on.
            skip_from: See `skip_session`.

        Returns:
            Matching turns with `id`, `session`, `role`, `text` and `time`,
            best match first.
        """
        words = re.findall(r"\w+", query)
        if not words:
            return []
        match = " OR ".join(f'"{w}"' for w in words)
        rows = self._q(
            "SELECT t.id, t.session, t.role, t.text, t.created "
            "FROM turns_fts f JOIN turns t ON t.id = f.rowid "
            "WHERE turns_fts MATCH ? AND t.user_id = ? "
            "AND NOT (t.session = ? AND t.id >= ?) "
            "ORDER BY bm25(turns_fts) LIMIT ?",
            (match, user, skip_session, skip_from, limit),
        )
        return [
            {"id": i, "session": s, "role": r, "text": t, "time": c}
            for i, s, r, t, c in rows
        ]

    def clear(self, session: str) -> int:
        """Deletes a conversation and its summary.

        Args:
            session: The conversation to delete.

        Returns:
            How many turns were deleted.
        """
        count = self._q(
            "SELECT count(*) FROM turns WHERE session = ?", (session,)
        )[0][0]
        self._q("DELETE FROM turns WHERE session = ?", (session,))
        self._q("DELETE FROM summaries WHERE session = ?", (session,))
        return int(count)

    # ---------- summaries of long conversations ----------

    def summary(self, session: str) -> tuple[str, int]:
        """Returns a session's summary and the last turn id it covers."""
        rows = self._q(
            "SELECT text, upto_id FROM summaries WHERE session = ?", (session,)
        )
        return (rows[0][0], rows[0][1]) if rows else ("", 0)

    def set_summary(
        self, session: str, user: str, text: str, upto_id: int
    ) -> None:
        """Saves a session's summary, covering turns up to `upto_id`."""
        self._q(
            "INSERT OR REPLACE INTO summaries "
            "(session, user_id, text, upto_id) VALUES (?, ?, ?, ?)",
            (session, user, text, upto_id),
        )

    # ---------- facts ----------

    def add_fact(self, user: str, fact: str) -> str:
        """Saves a fact about a user; saving it twice keeps one copy."""
        self._q(
            "INSERT OR IGNORE INTO facts (user_id, text) VALUES (?, ?)",
            (user, fact.strip()),
        )
        return "saved"

    def facts(self, user: str) -> list[str]:
        """Returns a user's facts, oldest first."""
        rows = self._q(
            "SELECT text FROM facts WHERE user_id = ? ORDER BY id", (user,)
        )
        return [t for (t,) in rows]

    def fact_rows(self, user: str) -> list[dict[str, Any]]:
        """Returns a user's facts with ids, for managing them."""
        rows = self._q(
            "SELECT id, text FROM facts WHERE user_id = ? ORDER BY id", (user,)
        )
        return [{"id": i, "text": t} for i, t in rows]

    def delete_fact(self, user: str, fact_id: int) -> None:
        """Deletes one of a user's facts by id."""
        self._q(
            "DELETE FROM facts WHERE user_id = ? AND id = ?", (user, fact_id)
        )

    def forget_matching(self, user: str, words: str) -> list[str]:
        """Deletes a user's facts that contain these words.

        Args:
            user: Whose facts.
            words: Text to look for, ignoring case.

        Returns:
            The facts that were deleted.
        """
        gone = [
            t for t in self.facts(user) if words.strip().lower() in t.lower()
        ]
        for text in gone:
            self._q(
                "DELETE FROM facts WHERE user_id = ? AND text = ?", (user, text)
            )
        return gone

    def forget(self, user: str) -> None:
        """Deletes all of a user's facts."""
        self._q("DELETE FROM facts WHERE user_id = ?", (user,))

    # ---------- meeting notes ----------

    def add_note(self, user: str, session: str, text: str) -> None:
        """Saves a meeting's notes, replacing earlier notes for it."""
        self._q(
            "INSERT OR REPLACE INTO notes (session, user_id, text) "
            "VALUES (?, ?, ?)",
            (session, user, text),
        )

    def notes(self, user: str, limit: int = 5) -> list[dict[str, Any]]:
        """Returns a user's most recent meeting notes, oldest first."""
        rows = self._q(
            "SELECT session, text, created FROM notes WHERE user_id = ? "
            "ORDER BY created DESC, rowid DESC LIMIT ?",
            (user, limit),
        )
        return [{"session": s, "text": t, "time": c} for s, t, c in rows[::-1]]

    # ---------- overview ----------

    def stats(self, user: str) -> dict[str, Any]:
        """Returns counts of what's stored for a user."""
        turns, chars, since = self._q(
            "SELECT count(*), coalesce(sum(length(text)), 0), min(created) "
            "FROM turns WHERE user_id = ?",
            (user,),
        )[0]
        facts = self._q("SELECT count(*) FROM facts WHERE user_id = ?", (user,))
        notes = self._q("SELECT count(*) FROM notes WHERE user_id = ?", (user,))
        return {
            "turns": turns,
            "characters": chars,
            "since": since,
            "facts": facts[0][0],
            "meetings": notes[0][0],
        }
