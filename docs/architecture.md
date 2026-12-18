# Architecture

Corebot is deliberately small: a standard-library Python server, one loop, two HTML pages, and
SQLite. The model work is done by the `claude` CLI, so Corebot runs on whatever the CLI is
signed in with: a Claude subscription on your own computer, or an API key on a server.

- [The pieces](#the-pieces)
- [One message, start to finish](#one-message-start-to-finish)
- [Talking to Claude](#talking-to-claude)
- [Tools](#tools)
- [Prompts and modes](#prompts-and-modes)
- [Memory](#memory)
- [Meeting notes](#meeting-notes)
- [The voice page](#the-voice-page)
- [Security model](#security-model)
- [Design choices](#design-choices)

## The pieces

```
 browser                               corebot (Python, one process)                      outside
┌──────────────────────┐   POST /chat   ┌──────────────┐   ┌──────────────┐   stdin/stdout  ┌────────────┐
│ voice.html           │ ─────────────▶ │ server.py    │──▶│ bot.py       │ ──────────────▶ │ claude -p  │──▶ Claude
│  speech in (STT)     │   POST /notes  │  local-only  │   │  the loop    │   (llm.py)      │ (CLI)      │
│  speech out (TTS)    │ ◀───────────── │  checks      │   │              │ ◀────────────── │            │
│  pop-out, uploads    │   GET pages    └──────────────┘   │   tools.py   │                 └────────────┘
├──────────────────────┤                                   │   memory.py ─┼──▶ data/corebot.db
│ chat.html            │                                   │   files    ──┼──▶ data/uploads/, data/meetings/
└──────────────────────┘                                   └──────────────┘
 terminal: python -m corebot ─────────────────────────────▶ bot.py (same loop, no server)
```

| File | Lines | Job |
|---|---|---|
| `corebot/bot.py` | ~370 | The loop, building prompts, tools, background summaries, attachments, meeting notes |
| `corebot/memory.py` | ~375 | SQLite: turns, full-text search, summaries, facts, notes; upgrades from older versions |
| `corebot/server.py` | ~235 | HTTP server: pages, `/chat`, `/notes`, `/history`, `/memory`, origin/host checks, team sign-in |
| `corebot/llm.py` | ~195 | Runs `claude -p`, enforces a JSON reply shape, parses tool calls |
| `corebot/tools.py` | ~100 | Safe calculator, current time, tool descriptions and runner |
| `corebot/__main__.py` | ~50 | `python -m corebot` (terminal) and `python -m corebot serve` |
| `corebot/static/voice.*` | ~1,000 | The voice page (`.html`, `.css`, `.js`): both modes, history, Memory panel, composer, pop-out, speech |
| `corebot/static/chat.*` | ~200 | The plain text chat page |
| `corebot/static/bubble.*` | ~950 | The floating bubble: round avatar, conversation below it, calls, call view, screen |
| `corebot/static/echo.js` | ~60 | Tells the user's voice from Corebot's own echo, so a call can be interrupted |
| `corebot/static/theme.js` | ~65 | Light or dark theme for every page, set before the page is drawn |
| `desktop/` | ~250 | Electron app that shows `/bubble` in a round, transparent, always-on-top window (`main.js`, `bounds.js`, `preload.js`); `install-app.sh` builds `Corebot Bubble.app` |
| `desktop/listen/main.swift` | ~95 | `corebot-listen`: hears one sentence with Apple's speech recognition, prints JSON lines, exits |
| `prompts/*.md` | — | Instructions: `system`, `personal`, `voice`, `meeting`, `notes`, `summary`, `greet` |

Every language follows its Google style guide (Python, JavaScript, HTML/CSS, shell, Swift),
checked by `scripts/check.sh` (see [development.md](development.md#code-style)). Each page keeps
structure, style and behaviour in separate `.html`, `.css` and `.js` files; the scripts are ES
modules with no build step.

## One message, start to finish

`Bot.chat(session, user, text, voice, files, meeting, personal, greet, parallel)` does this:

1. **Lock** on the user, so one person's turns run one at a time. Different people run in parallel.
2. **Build the system prompt:** `prompts/system.md`, plus the mode text (Personal or Meeting),
   plus the voice text for spoken replies, plus every fact saved about this user, plus the
   summary of the conversation's older part. In Personal mode it also adds the user's five
   most recent meeting notes.
3. **Save attachments:** each `data:` URL of an allowed type is written to
   `data/uploads/<user-hash>-<n>.<ext>`.
4. **Load the conversation:** the newest turns of this session that fit in 120,000
   characters, plus the new message.
5. **Parallel drafts** (only with `parallel` of 2 or more, never in meetings or greetings): up
   to 5 `claude` calls run at the same time on a thread pool. Each gets the same system prompt
   and history plus `prompts/draft.md` and one angle from `ANGLES`, and no Corebot tools. Drafts
   that fail are dropped. The drafts and `prompts/merge.md` are added to the system prompt.
6. **Ask Claude.** The reply is either text, or a list of tool calls.
7. **Run tools** if asked, append each result to the conversation, and ask again, for up to 5
   rounds.
8. **Save** the message (as `user`, or `meeting` for a meeting transcript) and the reply. In
   Meeting mode an empty reply means "stay quiet" and isn't saved.
9. Return `{"reply": ..., "tools": [...], "drafts": [...]}`. Drafts are never saved.
10. **Summarize in the background:** if enough older turns have fallen out of the window, fold
   them into the conversation's summary on another thread.

## Talking to Claude

`llm.py` runs the CLI once per model call:

```
claude -p --model opus --effort low
       --system-prompt <system + tool list + reply rules>
       --json-schema <{reply, tool_calls}>
       --tools WebSearch[,Read]  --allowedTools WebSearch [Read(/each/attachment)]
       --output-format json --no-session-persistence --strict-mcp-config --setting-sources ""
```

- **Input:** the conversation as plain lines, `role: text`, on stdin.
- **Output:** forced by `--json-schema` into one shape:
  ```json
  {"reply": "text for the user, or empty",
   "tool_calls": [{"name": "calculate", "arguments_json": "{\"expression\": \"2+2\"}"}]}
  ```
- **Built-in tools:** `WebSearch` runs inside the CLI, so Corebot never sees it as a tool call.
  `Read` is only switched on when there are attachments, and the permission names each file, so
  Claude can open those files and nothing else.
- **Isolation:** `--setting-sources ""` and `--strict-mcp-config` stop the CLI loading your
  personal Claude Code settings, hooks or MCP servers. `--no-session-persistence` keeps it from
  saving its own transcripts. It runs in the system temp folder, not the project.
- **Errors:** a CLI failure raises `RuntimeError`. The server turns that into a 502 with the
  message.

The model alias `opus` and `--effort low` are set in `Claude.__init__` and `Claude.reply`. Change
them there.

## Tools

Corebot's own tools are plain Python functions. Their signature and docstring become the tool
list in the prompt:

| Tool | What it does |
|---|---|
| `calculate(expression)` | Exact arithmetic. It parses the expression into a syntax tree and only allows numbers, `+ - * / % **`, and `sqrt`, `round`, `abs`. No `eval`; exponents are capped at 100. |
| `current_time(timezone)` | Date and time in an IANA zone such as `Asia/Tokyo` |
| `remember(fact)` | Saves a lasting fact about the current user |
| `forget(fact)` | Deletes the user's facts containing these words |
| `recall(query)` | Full-text search over all the user's past conversations and meetings |
| web search | Claude's built-in `WebSearch`, run by the CLI |

A tool error, such as a bad expression or an unknown tool, is sent back to Claude as
`error: ...`, so it can fix its input and try again.

## Prompts and modes

| Mode | Prompt added to `system.md` | Behavior |
|---|---|---|
| Chat page, terminal | none | Normal assistant |
| Personal (`personal: true`) | `PERSONAL` and recent meeting notes | Warm companion; follows up on what it knows |
| Spoken replies (`voice: true`) | `VOICE` | 1–3 short sentences, no markdown, numbers said aloud |
| Meeting (`meeting: true`) | `MEETING` | Silent unless addressed, asked a factual question, or a decision/action item is agreed |
| Meeting notes | `NOTES` (replaces the system prompt) | Markdown sections from the transcript, nothing invented |

Each is a file in `prompts/`. Summaries use `summary.md`, the Personal greeting uses `greet.md`,
and parallel drafts use `draft.md` (for each draft) and `merge.md` (for the final pass).
`remember`, `forget` and `recall` are built for each turn and bound to the current user, so they
can't touch anyone else's memory.

## Memory

Four layers: **recent history** sent in full (up to 120,000 characters), a **summary** of
everything older rewritten in the background, **recall** (full-text search over every turn),
and **facts**. The full design, database schema, upgrades and tuning are in
[memory.md](memory.md).

Sessions keep conversations apart:

| Session | Used by |
|---|---|
| `personal` | Personal mode, spoken and typed |
| `meeting-<UTC start time>` | One meeting |
| `web` | The text chat page |
| 8 random hex characters | Each terminal run |
| `<email>:<session>` | Any of the above, in team mode |

## Meeting notes

`Bot.save_meeting(session, user)`:

1. Reads every turn of the meeting, with times.
2. Refuses if nothing was heard (HTTP 400).
3. Asks Claude for notes with the `NOTES` prompt.
4. Writes `data/meetings/<session>.md`: a title, the notes, then the full transcript.
5. Stores the notes (without the transcript) in the `notes` table for Personal mode.

## The voice page

`voice.js` has no build step and no libraries. It uses these browser APIs:

| Feature | Browser API | Notes |
|---|---|---|
| Speech to text | `SpeechRecognition` | Chrome's regular online speech service, English (US) |
| Text to speech | `speechSynthesis` | Any English voice, online ones included; default Google US English |
| Live call | `getUserMedia({audio})` | Held open during a call so Chrome treats the tab as a call (needed for automatic pop-out) |
| Pop out | Document Picture-in-Picture | Moves the live `#card` element into the floating window and back; the stylesheets are linked there too |
| Automatic pop-out | `mediaSession` `enterpictureinpicture` handler | Chrome decides when to use it |
| Screen awareness | `getDisplayMedia` | Asked once; each message grabs a frame from a hidden `<video>` as JPEG |
| Attachments | `FileReader` → `data:` URLs | Sent in the JSON body |

**Personal call loop:** greeting → speak → listen (one utterance) → `/chat` with
`voice: true, personal: true` → speak → listen…

**Meeting loop:** continuous recognition. Each final phrase is added to the transcript and a
buffer. After 2.5 seconds without new speech, the buffer goes to `/chat` with `meeting: true`.
Only one review runs at a time; anything heard meanwhile waits for the next. If the browser
stops recognition on its own, the page restarts it.

## Security model

- **Local only by default.** The server binds to `127.0.0.1`. It answers only when the `Host`
  header is a local name and any `Origin` is local too, so other websites open in your browser
  can't use it (DNS rebinding and cross-site requests get 403). POST bodies must be JSON (415
  otherwise), which also blocks simple cross-site form posts.
- **Size limits:** a request body is capped at 25 MB (413), with at most 5 files per message on
  the server and 5 MB per file on the page.
- **Files Claude can read:** only the attachments of the current message, named one by one in
  the CLI's permissions. Tested: asking it to read `/etc/hosts` fails.
- **No code execution:** the calculator parses a syntax tree and never runs code.
- **Team mode:** the user's identity comes from a header set by your sign-in proxy
  (`COREBOT_USER_HEADER`). Requests without it get 401. Every session and fact is keyed by that
  identity. This is only safe when the proxy is the only way in; see [deploy.md](deploy.md).

More in [privacy-and-security.md](privacy-and-security.md).

## Design choices

- **The CLI instead of an SDK.** It runs on a Claude subscription login, which the API can't.
  The cost is a process start per model call (2–10 s per reply).
- **A JSON schema instead of native tool use.** One reply shape, enforced by the CLI, keeps the
  loop simple and the same for every mode.
- **Standard library only.** Nothing to install for the server itself. `uv` just provides Python.
- **Everything in the page is plain JavaScript.** No framework and no build step; it's served
  straight from disk, so editing it needs only a browser reload, not a restart.
- **Everything ever said is kept.** Instead of dropping old messages, Corebot summarizes them and
  keeps them searchable. Storage is tiny (text in SQLite); the prompt stays bounded.
- **The full earlier version** (API backend, rolling summaries, stage timings, JSONL logs) lives
  in `../corebot-v1-full/` for reference.
