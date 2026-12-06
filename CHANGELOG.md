# Changelog

## 1.0.0 — 2026-12-06

The first public release: the desktop bubble with calls, parallel thinking, and every language
in Google style with tests.

**Added**
- **Desktop bubble** (`desktop/`, Electron 45): a round avatar floating over every app,
  including full-screen ones. Click to show the Personal conversation below it, drag to move,
  red dot for new replies, offline state that reconnects. Served from the new `GET /bubble`.
  `desktop/install-app.sh` builds `Corebot Bubble.app` in Applications; it runs only when you
  open it.
- **Calls in the bubble**: Call and Hang up (always on the avatar), hands-free like Personal
  mode. Listening uses Apple's speech recognition through a small Swift helper,
  `desktop/listen/corebot-listen`, since the browser's speech recognition doesn't work in
  Electron.
- **Talk over the bubble to interrupt it.** It keeps listening while it speaks and stops when
  it hears you, ignoring its own voice from the speakers.
- **Call view in the bubble**: during a call the popped-out bubble shows your words at the top,
  the reply in large type, a glow in the state's colour, and controls for screen, chat, mic
  mute, speaker mute and hang up.
- **Screen in the bubble**: a Screen switch that sends a fresh picture of your screen (without
  the bubble) with every message, typed or spoken.
- **Think in parallel**: three drafts written at the same time, each seeing the same session
  history from a different angle, then merged into one reply. On both pages and as `parallel` on
  `POST /chat`; the response lists the `drafts`. New prompts `draft.md` and `merge.md`.
- **Light and dark theme:** a Theme setting on the voice page (System, Light or Dark), shared by
  the text chat page and the pop-out. System, the default, follows the computer as before.
- **One command for every check:** `scripts/check.sh` runs formatting, lint, types and unit
  tests for Python, JavaScript, HTML/CSS, shell and Swift (`--fix` formats first).
- 29 JavaScript unit tests (`npm test`, Node's built-in runner) for telling the user's voice from
  Corebot's echo, keeping the bubble window on screen, and the theme setting.
- 35 Python unit tests (from 31) and 51 live checks (from 41), covering parallel drafts, the
  speech settings, the bubble page and every page's scripts and stylesheets.

**Changed**
- **Google style in every language.** JavaScript follows the Google JavaScript Style Guide
  (clang-format and ESLint with JSDoc), HTML and CSS the Google HTML/CSS guide (Prettier), shell
  scripts the Google Shell guide (bash, `set -euo pipefail`, ShellCheck, shfmt) and Swift the
  Google Swift guide (swift-format). See [docs/development.md](docs/development.md#code-style).
- Each page's CSS and JavaScript moved out of its HTML into `chat`, `voice` and `bubble` `.css`
  and `.js` files, served by the same server; the scripts are ES modules. The echo filter is now
  its own module, `echo.js`, and the bubble window's sizing is `desktop/bounds.js`.
- `demo.py` uses a neutral example user.
- Released under the [MIT License](LICENSE).
- **The avatar is now original.** `corebot/static/avatar.webp` was a film still of a real
  actor; it is replaced by a generated mark — a luminous orb resting in a lit cradle, drawn
  by `corebot/static/avatar-src/make-avatar.swift` from gradients and geometry alone, with no
  photograph and no likeness of any person. Same 750x1108 portrait, so every crop the pages
  rely on (the 72px bubble, the 52px pip, the 240x320 panel) is unchanged. 66 KB to 16 KB.
- Spoken replies are shorter: one or two sentences, under about 40 words, with numbers as
  digits (the voice reads them aloud).
- No on-device speech for now: listening uses Chrome's regular online speech service, and the
  voice list includes online voices, with Google US English as the default.

## 0.4.0 — 2026-11-29

Long-term memory, and Google-style code.

**Added**
- Memory in four layers ([docs/memory.md](docs/memory.md)): recent history up to 120,000
  characters (`COREBOT_HISTORY_CHARS`) instead of the last 20 turns; a running summary of older
  conversation, written in the background; `recall`, full-text search (SQLite FTS5) over every
  past conversation and meeting; and `forget` for facts that change.
- The voice and chat pages load your conversation on open; **Show earlier** pages back to the
  beginning.
- A **Memory** panel: message count, facts with Forget, the conversation summary, meeting notes,
  Forget all facts, and Clear this conversation.
- API: `GET /history`, `GET /memory`, `POST /memory`, and `greet` on `POST /chat`.
- Prompts moved to `prompts/` (one file per mode), with new `summary.md` and `greet.md`.
- Code checks: ruff (Google docstring convention, 80 columns, one import per line) and mypy in
  strict mode, configured in `pyproject.toml`; install with `uv run --extra dev`.
- 31 unit tests (from 19) and 41 live checks (from 35).

**Changed**
- All Python rewritten to the Google Python Style Guide: Google docstrings, full type hints,
  modules imported by name.
- The Personal greeting request is no longer saved as if the user had said it.
- The server answers every error as JSON, including 400 for bad field values and 500 for the
  unexpected.
- Unit tests and the live check never write to `data/`.

**Upgrading:** the database upgrades itself on first start (adds `user_id` to turns, builds
the search index). Back up `data/corebot.db` first if you want to be able to go back.

## 0.3.0 — 2026-11-29

The companion release.

**Added**
- Voice page with two modes, **Personal** and **Meeting**, switched at the top of the panel.
- Personal mode: tap to talk hands-free with a greeting, one ongoing conversation, and knowledge
  of your five most recent meetings.
- Meeting mode: silent listening with private notes only when useful; ask about the meeting by
  typing.
- Meeting notes: summary, decisions, action items, open questions and the full transcript, saved
  to `data/meetings/` automatically or with Save notes (`POST /notes`).
- Message box with attachments (images, PDFs, text files) by button, paste or drag and drop.
- Pop out: the whole panel floats over other apps (Document Picture-in-Picture), including
  automatic pop-out during calls where Chrome allows it.
- Screen awareness: an optional screenshot with every message.
- Avatar, voice picker, on-device speech recognition where the browser supports it, and only
  on-device voices.
- Team deployment: `COREBOT_HOSTS`, `COREBOT_BIND`, `COREBOT_USER_HEADER`, separate history for
  each user, Dockerfile and `compose.yaml` with Cloudflare Access.
- `tests/live_check.py`: 35 end-to-end checks against real Claude.
- Documentation in `docs/`.

**Changed**
- One lock per user instead of one for everyone.
- Request bodies are capped at 25 MB.
- `DEPLOY.md` moved to `docs/deploy.md`.
- System prompt updated to match how tools and facts work now.

**Fixed**
- Databases from 0.1 only allowed `user`/`assistant` roles, which broke meeting mode. They're now
  upgraded on start, keeping every row.
- The avatar wasn't readable inside the Docker image.

## 0.2.0 — 2026-11-28

The simple rewrite, about 450 lines.

- Replies only through the `claude` CLI on your Claude login; the API backend was removed.
- Memory is just turns and facts; all facts go into every prompt.
- Chat page, a first voice page, and the macOS always-on service (`deploy/install.sh`).
- The full 0.1 version is kept in `../corebot-v1-full/`.

## 0.1.0 — 2026-11-25

First version: a staged pipeline (validate, recall, respond, persist, compact, log), API and CLI
backends, rolling summaries, keyword recall of facts, and JSONL turn logs.
