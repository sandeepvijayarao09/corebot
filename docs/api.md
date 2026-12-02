# HTTP API

The server listens on `http://127.0.0.1:8787` by default. Every request must come from a local
host and origin unless you've configured a team deployment (see [deploy.md](deploy.md)).

| Method | Path | Returns |
|---|---|---|
| GET | `/` | The text chat page |
| GET | `/voice` | The voice page |
| GET | `/bubble` | The floating bubble view (used by the desktop app) |
| GET | `/avatar.webp` | The avatar image |
| GET | `/health` | `{"ok": true}` |
| GET | `/history` | One page of a conversation |
| GET | `/memory` | Facts, summary, meeting notes and counts |
| POST | `/chat` | A reply from Corebot |
| POST | `/notes` | Saved notes for one meeting |
| POST | `/memory` | Forget facts or clear a conversation |

## POST /chat

Send one message and get one reply.

**Request** (`Content-Type: application/json`):

| Field | Type | Default | Meaning |
|---|---|---|---|
| `message` | string | required | What the user said or typed. Blank gets a canned "Say something" reply. |
| `session` | string | `"web"` | Which conversation this belongs to. See [sessions](architecture.md#memory). |
| `voice` | bool | `false` | The reply will be spoken: keep it short, with no markdown. |
| `personal` | bool | `false` | Companion mode: warmer, and knows your recent meeting notes. |
| `meeting` | bool | `false` | `message` is meeting transcript. The reply may be empty, meaning "say nothing". |
| `greet` | bool | `false` | Ignore `message` and greet the user. Only the greeting is saved. |
| `parallel` | bool or int | `0` | Write drafts at the same time and merge them into the reply: `true` for 3, or a number up to 5. `0` or `1` for none. Ignored with `meeting` or `greet`. |
| `files` | string[] | `[]` | Up to 5 `data:` URLs. Types: `image/png`, `image/jpeg`, `image/webp`, `image/gif`, `application/pdf`, `text/plain`, `text/markdown`, `text/csv`. Other types are ignored. |

**Response** `200`:

```json
{"reply": "18% of 2400 is 432.", "tools": ["calculate"], "drafts": []}
```

`drafts` holds the parallel drafts the reply was merged from, in order (empty without
`parallel`). They aren't saved.

`tools` lists Corebot's own tools used for this reply, in order (`calculate`, `current_time`,
`remember`, `forget`, `recall`). Web search runs inside Claude and isn't listed.

**Examples:**

```bash
curl -s http://127.0.0.1:8787/chat -H 'Content-Type: application/json' \
  -d '{"message": "What time is it in Tokyo?", "session": "personal", "personal": true}'
```

```bash
curl -s http://127.0.0.1:8787/chat -H 'Content-Type: application/json' \
  -d "{\"message\": \"What's in this image?\", \"files\": [\"data:image/png;base64,$(base64 < shot.png)\"]}"
```

## POST /notes

Summarize a meeting and save the notes.

**Request:**

```json
{"session": "meeting-2026-11-29T072119"}
```

**Response** `200`:

```json
{"markdown": "# Meeting notes, 2026-11-29 07:21\n\n## Summary\n- ...\n\n## Transcript\n\n[07:21] ...",
 "path": "/…/corebot/data/meetings/meeting-2026-11-29T072119.md",
 "name": "meeting-2026-11-29T072119.md"}
```

Saving the same meeting again overwrites the file and updates the stored notes.

**Response** `400` when nothing was heard in that session:

```json
{"error": "nothing was heard in this meeting yet"}
```

## GET /history

One page of a conversation, newest page first, for scrolling back.

| Query | Default | Meaning |
|---|---|---|
| `session` | `web` | The conversation |
| `before` | `0` | Only turns with a smaller id; `0` for the newest page |
| `limit` | `50` | Page size, at most 500 |

```json
{"turns": [{"id": 66, "role": "user", "text": "hi", "time": "2026-11-28 23:24:16"},
           {"id": 67, "role": "assistant", "text": "Hey! Good to see you.", "time": "2026-11-28 23:24:16"}],
 "more": false}
```

`role` is `user`, `assistant` or `meeting` (meeting transcript). Turns are oldest first within the
page. To load the page before it, pass the first turn's `id` as `before`; `more` says whether one
exists.

## GET /memory

Everything Corebot remembers about the user, for the Memory panel.

| Query | Meaning |
|---|---|
| `session` | Whose summary to include (default `web`) |

```json
{"facts": [{"id": 7, "text": "lives in Denver"}],
 "summary": "- Planning a trip to Lisbon in June\n- ...",
 "notes": [{"session": "meeting-2026-11-29T072119", "time": "2026-11-29 07:25:02", "text": "## Summary\n- ..."}],
 "stats": {"turns": 412, "characters": 98231, "since": "2026-11-26 05:16:12", "facts": 3, "meetings": 2}}
```

`notes` are the 20 most recent, newest first.

## POST /memory

Change what Corebot remembers. Every action returns `{"ok": true}` (plus `deleted` for
`clear_conversation`).

| Body | Does |
|---|---|
| `{"action": "forget_fact", "id": 7}` | Deletes one fact |
| `{"action": "forget_all_facts"}` | Deletes all of the user's facts |
| `{"action": "clear_conversation", "session": "personal"}` | Deletes a conversation's turns, summary and search entries; returns `deleted` (turn count). Can't be undone. |

## Errors

Errors are JSON: `{"error": "..."}`.

| Status | When |
|---|---|
| 400 | Body isn't valid JSON, `message` is missing, a field has the wrong type, `parallel` is out of range, an unknown `/memory` action, or a meeting has nothing to summarize |
| 401 | Team mode is on and the sign-in header is missing |
| 403 | The request isn't from a local host/origin (or a configured team host), or the path is unknown for POST |
| 404 | Unknown GET path |
| 413 | Body over 25 MB |
| 415 | `Content-Type` isn't `application/json` |
| 500 | Something unexpected went wrong; the message says what |
| 502 | The `claude` CLI failed. The message says why; most often it's "Not logged in". |

## Team mode

With `COREBOT_USER_HEADER` set, the server reads the signed-in user from that header on every
POST. Each user's sessions are stored as `<user>:<session>`, so two people both using
`"personal"` never see each other's conversations, facts, notes or search results. `/history` and
`/memory` need the header too. See [deploy.md](deploy.md).
