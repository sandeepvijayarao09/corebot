# Memory and chat history

Corebot keeps everything you've ever said to it, and uses as much of it as
possible in every reply. Nothing ages out: older conversation is condensed
into a summary, and every word stays searchable.

- [The four layers](#the-four-layers)
- [What goes into each prompt](#what-goes-into-each-prompt)
- [Recent history](#recent-history)
- [Summaries](#summaries)
- [Recall: searching everything](#recall-searching-everything)
- [Facts](#facts)
- [Meeting notes](#meeting-notes)
- [Managing your memory](#managing-your-memory)
- [The database](#the-database)
- [Tuning](#tuning)
- [How it's tested](#how-its-tested)

## The four layers

| Layer | Holds | How Claude gets it | Kept |
|---|---|---|---|
| **Recent history** | The newest turns of the current conversation | Sent in full with every message | Up to 120,000 characters (about 30,000 tokens) |
| **Summary** | Everything older than that, condensed | In the system prompt | Rewritten as the conversation grows |
| **Recall** | Every turn of every conversation and meeting | Claude searches it with the `recall` tool when you mention the past | Forever |
| **Facts** | Lasting things about you ("is vegetarian") | In the system prompt, in every conversation | Until you or Claude delete them |

Personal mode also gets your **five most recent meeting notes**.

```
            ┌──────────── one conversation (session) ────────────┐
 oldest ──▶ │ turn turn turn turn … │ turn turn turn turn turn  │ ◀── newest
            └───────────────────────┴───────────────────────────┘
               folded into the            recent history:
               summary in the             sent in full, up to
               background                 HISTORY_CHARS
            ╰────────── all of it: full-text indexed, searchable with recall ──╯
```

## What goes into each prompt

In order:

1. `prompts/system.md`, the base rules,
2. the mode (`personal.md`, `meeting.md`) and `voice.md` for spoken replies,
3. **What you know about the user:** every saved fact,
4. **Summary of the earlier part of this conversation**, if there is one,
5. in Personal mode, your five most recent **meeting notes**,
6. the tool list, including `recall`, `remember` and `forget`,

and then, as the conversation, the **recent history** plus your new message.

## Recent history

`Memory.window(session, HISTORY_CHARS)` walks back from the newest turn and
stops when the next turn would go over the budget. The newest turn is always
included, however long it is. The default budget is 120,000 characters,
about 30,000 tokens: enough for several hundred normal messages. With a full
window, a reply took about 6 seconds in testing, against 3–5 seconds for a
short chat.

Once a session is longer than the budget, the window's first turn moves
forward in steps of `WINDOW_STEP` (20) turns rather than one at a time. The
window then holds a little less than the budget, but its opening stays the same
for many messages in a row, which is what prompt caching needs.

## Prompt caching

Each turn goes to Claude as its own text block, newest last (`llm.py`, and
`ClaudeClient.swift` in the Mac app). Claude Code caches the prompt up to the
last block, so on the next message everything before the new turn (the
instructions, facts, summary and earlier turns) is read back from the cache at
a tenth of the normal input price. Only the newest turns are new.

In a live run with 120 turns of history, about 88% of each reply's input came
from the cache after the first message, and replies cost about 78% less. The
cache resets when the facts, the summary or the window's opening change, and
after about five minutes without a message.

## Summaries

When turns fall out of the window, they're folded into a running summary for
that conversation:

- It runs **after** the reply, on a background thread, so it never slows you
  down.
- It waits until at least 8,000 characters of older, unsummarized text have
  built up, so it runs occasionally rather than every turn.
- Claude rewrites the summary with `prompts/summary.md`: names, dates, plans,
  decisions, preferences, promises and open questions are kept, and small
  talk is dropped. Newer information replaces older. It stays under 500
  words.
- The `summaries` table remembers the last turn each summary covers, so no
  turn is summarized twice or missed.
- Only one summary per conversation is written at a time.

The summary appears in the Memory panel, so you can see what Corebot carries
forward.

## Recall: searching everything

Every turn is indexed with SQLite's FTS5 full-text search as soon as it's
saved. Triggers keep the index in sync when turns are added or deleted. When
you mention something that isn't in the recent history or the summary ("what
was the name of that hotel?", "what did I say about Jordan last month?"),
Claude calls:

```
recall(query="hotel Lisbon")
```

and gets back the eight best matches, ranked by BM25, from all your
conversations and meetings, each with its date and conversation:

```
[2026-11-02 18:40 · personal] user: Book the Lisbon hotel near Alfama
```

Recall only searches **your** turns, and skips what Claude can already see in
the recent history.

## Facts

Facts are short statements about you that hold everywhere: in Personal mode,
meetings, the chat page and the terminal.

- **remember(fact):** Claude saves one when you share something lasting.
  Saving the same fact twice keeps one copy.
- **forget(fact):** Claude deletes facts containing the given words, for
  example when something changes ("I moved to Denver" deletes "lives in
  Boston", then remembers "lives in Denver"), or when you ask it to forget.
- It never saves passwords, keys or other secrets.

## Meeting notes

When a meeting's notes are saved, the notes (without the transcript) go into
the `notes` table and Personal mode gets the five most recent. The full
transcript stays in the meeting's own conversation, so `recall` can still
find anything said in it.

## Managing your memory

| To | Do |
|---|---|
| See what Corebot knows | Voice page → **Memory**: message count, every fact, the conversation's summary, meeting notes |
| Delete one fact | Memory → **Forget** next to it, or tell Corebot ("forget that I live in Boston") |
| Delete all facts | Memory → **Forget all facts**, or `/forget` in the terminal |
| Delete a conversation | Memory → **Clear this conversation**. This deletes its turns, its summary and its search entries, and can't be undone. |
| Scroll back | The log loads the latest 50 messages; **Show earlier** loads 50 more, back to the beginning |
| Start completely fresh | Stop Corebot and delete `data/` |

## The database

All in `data/corebot.db`:

```sql
turns     (id, session, role, text, created, user_id)   -- role: user | assistant | meeting
turns_fts (text)                                        -- FTS5 index over turns.text
summaries (session, user_id, text, upto_id)             -- upto_id: last turn the summary covers
facts     (id, user_id, text)                           -- unique per user
notes     (session, user_id, text, created)             -- meeting notes
```

**Upgrades are automatic.** On start, `Memory` brings older databases up to
date and keeps every row:

| From | Change |
|---|---|
| 0.1 | Rebuilds `turns` without the user/assistant-only rule and drops the old `summaries` table |
| 0.2–0.3 | Adds `user_id` to turns (team sessions `<user>:<session>` get their owner back) |
| any | Builds the search index for turns saved before search existed |

Back the file up before upgrading if you want to be able to go back.

## Tuning

| Setting | Default | Where |
|---|---|---|
| Recent history budget | 120,000 characters | `COREBOT_HISTORY_CHARS` environment variable |
| When to update the summary | 8,000 characters of older text | `SUMMARIZE_AFTER_CHARS` in `bot.py` |
| Recall results | 8 | `RECALL_RESULTS` in `bot.py` |
| Meeting notes in Personal mode | 5 | `notes(user, limit=5)` in `memory.py` |
| History page size | 50 | `PAGE_SIZE` in `server.py` |

A bigger history budget means more context per reply but slower, costlier
replies. Opus's context window is far larger than the default, so you can
raise it a lot. A smaller budget leans more on the summary and recall.

## How it's tested

Unit tests (no network) cover the window budget, summaries being written,
used and not written too early, recall finding older conversations but not
other users' or what's already visible, forget, clearing a conversation and
its index, paging, and upgrading 0.1 databases including the search index.

The live check (`tests/live_check.py`) runs it with real Claude:
- Recall finds a wedding mentioned only in another conversation.
- A changed fact is replaced (Boston → Denver).
- A forced overflow writes a summary, and a locker code from the start of
  the conversation still comes back.
- A reply with a full 120,000-character history takes about 6 seconds.
