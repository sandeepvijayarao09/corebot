# Development

## Setup

You need Python 3.10 or newer (uv will fetch one), [uv](https://docs.astral.sh/uv/), and the
`claude` CLI signed in (`claude auth login`). The server has no third-party dependencies.

For the checks you also need Node.js 20 or newer (ESLint, Prettier and the JavaScript tests,
installed by `npm install` in the project folder) and, on a Mac, `brew install clang-format
shellcheck shfmt`. Swift's formatter comes with Xcode.

```bash
uv run python -m corebot serve
```

Then open http://127.0.0.1:8787/voice. Page changes (HTML, CSS, JavaScript) show up on reload. Python changes need a
restart: stop the server with Ctrl+C, or run `launchctl kickstart -k gui/$(id -u)/com.corebot.server`
if it's installed as a service.

Other ways to run it:

| Command | Does |
|---|---|
| `uv run python -m corebot` | Terminal chat (`/facts`, `/forget`, `/quit`) |
| `uv run python -m corebot serve` | The web pages on port 8787 |
| `uv run python demo.py` | A 5-turn live demo with a throwaway database |

## Project layout

```
corebot/
├── corebot/
│   ├── __main__.py       entry point: terminal chat or `serve`
│   ├── bot.py            Bot.chat (the loop), Bot.save_files, Bot.save_meeting, mode prompts
│   ├── llm.py            Claude.reply: runs `claude -p`, JSON schema, parses tool calls
│   ├── tools.py          calculate, current_time, describe, run
│   ├── memory.py         Memory: turns, facts, notes; old-schema upgrade
│   ├── server.py         make_handler, serve; settings from environment variables
│   └── static/           chat, voice and bubble pages (.html, .css, .js), echo.js, theme.js,
│                         avatar.webp
├── desktop/              the bubble app: main.js, bounds.js, preload.js, offline page,
│                         install-app.sh, listen/ (the Swift call listener)
├── prompts/              instructions: system, personal, voice, meeting, notes, summary, greet,
│                         draft, merge
├── tests/
│   ├── test_corebot.py   Python unit tests (fake Claude, no network)
│   ├── js/               JavaScript unit tests (node --test)
│   └── live_check.py     end-to-end checks against real Claude
├── scripts/check.sh      every check in one command
├── deploy/               macOS LaunchAgent: install.sh, uninstall.sh, status.sh
├── docs/                 these guides
├── Dockerfile, compose.yaml, .env.example    team deployment
├── demo.py
└── data/                 created on first run; not in git (see below)
```

`data/` holds everything Corebot saves:

```
data/
├── corebot.db        history, facts, meeting notes (SQLite)
├── meetings/         one Markdown file per saved meeting
├── uploads/          the latest attachments and screenshots, per user
└── server.log        service output (when installed with deploy/install.sh)
```

## Tests

Run everything that must pass before a change is done (formatting, lint, types and unit tests
for every language) with one command:

```bash
scripts/check.sh
```

`scripts/check.sh --fix` formats files in place first. Checks whose tool isn't installed are
reported as skipped.

**Python unit tests:** 35 tests, about 4 seconds, with no network. A `FakeClaude` returns scripted
replies and records what it was sent.

```bash
uv run --extra dev pytest -q
```

They cover the conversation loop and tools; the memory system (history budget, summaries,
recall, forget, clearing, paging, upgrading old databases); attachments; the CLI adapter's
arguments and file permissions; meetings and Personal mode; the calculator's safety; and the
server (pages, `/history`, `/memory`, bad input, rejecting other websites, team users kept
apart), parallel drafts, and that every page's scripts and stylesheets are served. Test files go
in pytest's temp folders, never in `data/`.

**JavaScript unit tests:** 29 tests with Node's built-in runner, no browser needed. They cover
`echo.js` (telling the user's voice from Corebot's echo during a call) and `desktop/bounds.js`
(keeping the bubble window on screen as it grows and shrinks) and `theme.js` (the light and
dark theme setting).

```bash
npm test
```

**Live check:** 51 end-to-end checks against real Claude, about five minutes, using your login.
They run on throwaway servers with a temporary database, so your data isn't touched.

```bash
uv run --extra dev python tests/live_check.py
```

It checks the pages and every security rejection; chat, the calculator, time zones, web search,
facts carried into a new session, and short spoken replies; recall, forget, summaries and a
reply with a full history; reading an image, a PDF and a text
file, and being unable to read other files; meeting mode staying silent or writing a note on six
sample lines (someone else's action item may go either way); asking about a meeting; saving notes; Personal mode's greeting, knowledge of
meeting action items, and memory of you; parallel drafts and the speech settings; and team
mode. It exits non-zero if anything fails.

**Docker image:**

```bash
docker build -t corebot:test .
docker run --rm -p 127.0.0.1:18787:8787 -e COREBOT_HOSTS=localhost,127.0.0.1 corebot:test
curl -s localhost:18787/health
```

**The voice page and the bubble** need a real microphone, speaker and screen, so beyond the
unit tests above, check them by hand after changing them:

1. Personal: tap, hear a greeting, ask a question, interrupt it, Disconnect.
2. Meeting: talk for a minute, say "Corebot, what's 2 plus 2", then Stop listening and confirm
   the notes appear.
3. Type a message with a pasted screenshot in each mode.
4. Pop out, send a message from the floating window, close it.
5. Bubble: open it, drag it, send a message; Call, talk over a reply to stop it, mute and unmute
   the mic and speaker, Hang up; turn Screen on and ask what's on screen.

## Adding a tool

Write a function with type hints and a one-line docstring in `tools.py`:

```python
def convert_units(value: float, from_unit: str, to_unit: str) -> str:
    """Convert between units, e.g. 5, 'km', 'mi'."""
    ...
```

Add it to the `tools` dict in `Bot.chat`:

```python
tools = {"calculate": tl.calculate, "current_time": tl.current_time,
         "convert_units": tl.convert_units, ...}
```

That's all. The signature and docstring become the description Claude sees. Anything the
function raises is returned to Claude as `error: ...`. Add a unit test with
`use("convert_units", ...)` in `test_corebot.py`.

## Changing what Corebot says

| To change | Edit |
|---|---|
| Base personality and rules | `prompts/system.md` |
| Personal mode, spoken replies, Meeting mode, meeting notes | `prompts/personal.md`, `voice.md`, `meeting.md`, `notes.md` |
| Conversation summaries, the Personal greeting | `prompts/summary.md`, `greet.md` |
| When Meeting mode reviews what it heard | `MEETING_PAUSE_MS` in `voice.js` |
| Model and effort | `Claude(model=...)` and `--effort` in `llm.py` |
| How much history it sends | `COREBOT_HISTORY_CHARS` (default 120,000) |
| When summaries update, how many recall results | `SUMMARIZE_AFTER_CHARS`, `RECALL_RESULTS` in `bot.py` |
| How many meetings Personal mode knows | `notes(user, limit=5)` in `memory.py` |

Prompt changes take effect after a restart. Re-run `tests/live_check.py`, since its meeting checks
depend on the wording.

## Code style

Every language follows its Google style guide, and `scripts/check.sh` enforces each one:

| Language | Guide | Checked by | Settings |
|---|---|---|---|
| Python | [Python](https://google.github.io/styleguide/pyguide.html) | ruff (format, lint with the `google` docstring convention), mypy strict | `pyproject.toml` |
| JavaScript | [JavaScript](https://google.github.io/styleguide/jsguide.html) | clang-format `--style=Google`, ESLint with the guide's rules and JSDoc | `.clang-format`, `eslint.config.js` |
| HTML and CSS | [HTML/CSS](https://google.github.io/styleguide/htmlcssguide.html) | Prettier: 2-space indent, double-quoted attributes, single quotes in CSS | `.prettierrc.json` |
| Shell | [Shell](https://google.github.io/styleguide/shellguide.html) | ShellCheck, shfmt (`-i 2 -bn -ci`) | flags in `scripts/check.sh` |
| Swift | [Swift](https://google.github.io/swift/) | swift-format: 2-space indent, 100 columns | `.swift-format` |

In short: Python has docstrings with `Args:`, `Returns:` and `Raises:`, type hints everywhere,
80-column lines and modules imported by name. JavaScript uses ES modules, `const` and `let`,
single quotes, braces on every multi-line block, and JSDoc on every function. Each page keeps
structure, style and behaviour in separate `.html`, `.css` and `.js` files. Shell scripts are
bash with `set -euo pipefail`, a `main` function and quoted `"${variables}"`. Test functions
don't need annotations or docstrings.

## Conventions

- Keep it small. A feature should be the least code that works, with no new layers or
  dependencies unless they earn their place.
- The page builds all user-visible text with `textContent`, never `innerHTML`, so model output
  can't inject markup.
- Anything with a side effect on the user's machine (files, memory) belongs to a specific user,
  keyed by their identity.
